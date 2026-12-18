"""Deterministic, reference-based factual claim checker (Python 3.9+)."""

import argparse
import json
import re
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

# A claim needs this fraction of its unique content terms for full support.
SUPPORTED_COVERAGE = 0.80
# Below this fraction, the evidence is too weak to support a claim.
PARTIAL_COVERAGE = 0.40
# Contradictions require strong lexical alignment, not just different facts.
CONTRADICTION_COVERAGE = 0.60
MIN_CONTRADICTION_TERMS = 2
# Retrieval uses weighted claim coverage and Jaccard similarity.
COVERAGE_WEIGHT = 0.70
# A bare four-digit integer in this range is treated as a possible year.
MIN_YEAR, MAX_YEAR = 1500, 2099

SUPPORTED = "Supported"
PARTIAL = "Partially Supported"
UNSUPPORTED = "Not Supported"

STOPWORDS = set("""
a an the and or but of in on at by for from to with as is am are was were
be been being has have had do does did it its this that these those they
their he she his her we our you your i my which who whom whose what when
where how than then also very there here can could will would shall should
may might must not no never without none
""".split())
NEGATIONS = {"not", "no", "never", "without", "none"}
ANTONYM_PAIRS = (
    ("increase", "decrease"), ("rise", "fall"), ("before", "after"),
    ("first", "last"), ("higher", "lower"), ("high", "low"),
    ("allowed", "banned"), ("allowed", "prohibited"), ("approve", "reject"),
    ("accept", "reject"), ("open", "closed"), ("enable", "disable"),
    ("hire", "fire"), ("include", "exclude"), ("permit", "forbid"),
    ("present", "absent"), ("true", "false"), ("success", "failure"),
    ("more", "less"), ("maximum", "minimum"),
)
MONTHS = {name.lower(): index for index, name in enumerate(
    ("January", "February", "March", "April", "May", "June", "July",
     "August", "September", "October", "November", "December"), 1)}
MONTHS.update({name[:3]: index for name, index in list(MONTHS.items())})
MONTHS["sept"] = 9
MONTH_PATTERN = "|".join(sorted(MONTHS, key=len, reverse=True))
DATE_PATTERN = re.compile(
    r"\b(?:"
    r"\d{4}-\d{1,2}-\d{1,2}"
    rf"|(?:{MONTH_PATTERN})\.?\s+\d{{1,2}}(?:st|nd|rd|th)?[,]?\s+\d{{4}}"
    rf"|\d{{1,2}}(?:st|nd|rd|th)?\s+(?:{MONTH_PATTERN})\.?[,]?\s+\d{{4}}"
    r")\b", re.IGNORECASE,
)
SCALES = {"thousand": 1000, "million": 10**6,
          "billion": 10**9, "trillion": 10**12}
NUMBER_PATTERN = re.compile(
    r"(?<![\w.])(?P<value>[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)"
    r"(?:\s+(?P<scale>thousand|million|billion|trillion)\b)?"
    r"(?:\s*(?P<percent>%|percent(?:age\s+points?)?\b))?(?!\w)",
    re.IGNORECASE,
)
WORD_PATTERN = re.compile(r"[^\W\d_]+", re.UNICODE)
ENTITY_PATTERN = re.compile(r"\b[A-Z][A-Za-z]*(?:\s+[A-Z][A-Za-z]*)*\b")
CLAUSE_VERBS = set("""
is am are was were be been being has have had do does did can could will would
shall should may might must approve reject allow ban increase decrease rise
fall open close start end launch build buy sell make use contain include
support cost weigh measure employ serve run work live lead win lose grow
reach hold provide offer report record produce create release found
exist belong become remain receive deliver operate study travel earn
write read visit join move manufacture charge ship say state announce
fly drive walk speak listen eat drink transform discover travel host publish
manage hire fire design protect prevent reduce develop carry buy supply pay
""".split())
IRREGULAR_VERBS = {
    "rose": "rise", "risen": "rise", "fell": "fall", "fallen": "fall",
    "built": "build", "bought": "buy", "sold": "sell", "made": "make",
    "ran": "run", "grew": "grow", "grown": "grow", "won": "win",
    "lost": "lose", "led": "lead", "held": "hold", "became": "become",
    "wrote": "write", "written": "write", "said": "say", "began": "begin",
}
ABBREVIATIONS = {"mr", "mrs", "ms", "dr", "prof", "sr", "jr", "st", "vs",
                 "etc", "e.g", "i.e"} | {month for month in MONTHS if len(month) <= 4 and month != "may"}


@dataclass
class Facts:
    """Normalized facts and lexical information extracted from one sentence."""

    numbers: List[str]
    dates: List[str]
    entities: List[str]
    negations: List[str]
    terms: Set[str]


@dataclass
class ClaimResult:
    """Serializable result for one atomic claim."""

    claim: str
    verdict: str
    explanation: str
    evidence: Optional[str]
    contradiction: bool
    contradiction_reason: Optional[str]
    matched_numbers: List[str]
    mismatched_numbers: List[str]
    evidence_numbers: List[str]
    matched_dates: List[str]
    mismatched_dates: List[str]
    evidence_dates: List[str]
    missing_entities: List[str]
    coverage: float
    similarity: float


def _unique(values: List[str]) -> List[str]:
    """Remove duplicates while retaining the original order."""
    return list(dict.fromkeys(values))


def _parse_date(value: str) -> Optional[str]:
    """Convert a supported calendar date to ISO format, if valid."""
    try:
        if re.fullmatch(r"\d{4}-\d{1,2}-\d{1,2}", value):
            year, month, day = map(int, value.split("-"))
        else:
            parts = re.findall(r"[a-zA-Z]+|\d+", re.sub(
                r"(\d)(st|nd|rd|th)\b", r"\1", value, flags=re.I))
            if parts[0].isdigit():
                day, month, year = int(parts[0]), MONTHS[parts[1].lower()], int(parts[2])
            else:
                month, day, year = MONTHS[parts[0].lower()], int(parts[1]), int(parts[2])
        return date(year, month, day).isoformat()
    except (ValueError, KeyError, IndexError):
        return None


def _number_value(match: re.Match) -> str:
    """Represent an exact decimal and optional magnitude/percent uniformly."""
    raw = match.group("value").replace(",", "")
    number = Decimal(raw)
    scale = match.group("scale")
    if scale:
        # Moving the decimal point avoids rounding very large numbers.
        exponent = len(str(SCALES[scale.lower()])) - 1
        number = Decimal((number.as_tuple().sign,
                          number.as_tuple().digits,
                          number.as_tuple().exponent + exponent))
    value = format(number, "f")
    if "." in value:
        value = value.rstrip("0").rstrip(".")
    if number == 0:
        value = "0"
    if match.group("percent"):
        # Percentage points and percentages are distinct quantities.
        suffix = "%pt" if "point" in match.group("percent").lower() else "%"
        value += suffix
    return value


def _looks_like_year(text: str, match: re.Match) -> bool:
    """Approximate bare calendar years, excluding explicit quantity contexts."""
    raw = match.group("value")
    if (not re.fullmatch(r"\d{4}", raw) or not MIN_YEAR <= int(raw) <= MAX_YEAR
            or match.group("scale") or match.group("percent")):
        return False
    preceding = text[:match.start()].rstrip().lower()
    following = text[match.end():].lstrip().lower()
    if preceding.endswith(("$", "₹", "£", "€")):
        return False
    # Obvious quantity units and counting verbs are not calendar dates.
    if re.match(r"(?:kg|g|mg|km|m|cm|mm|gb|mb|tb|hz|kw|usd|dollars|euros|"
                r"rupees|liters|litres|meters|metres|miles|hours|minutes|seconds)\b", following):
        return False
    if re.search(r"\b(?:has|have|had|contains?|holds?|employs?|produces?|"
                 r"counts?|sold|bought|received|costs?|weighs?)$", preceding):
        return False
    if re.search(r"\b(?:in|during|since|until|before|after|by|from|through|of)$", preceding):
        return True
    # A following plural noun commonly signals a count (e.g., 2000 employees).
    next_word = re.match(r"([a-z]+)\b", following)
    if next_word and next_word.group(1).endswith("s") and next_word.group(1) not in {
            "was", "is", "has", "does", "as", "this"}:
        return False
    return True


def _fact_spans(text: str) -> List[Tuple[int, int, str, str]]:
    """Find nonoverlapping numeric and date spans in their original order."""
    spans = []
    for match in DATE_PATTERN.finditer(text):
        value = _parse_date(match.group())
        if value:
            spans.append((match.start(), match.end(), "date", value))
    for match in NUMBER_PATTERN.finditer(text):
        if any(match.start() < end and match.end() > start
               for start, end, _, _ in spans):
            continue
        kind = "date" if _looks_like_year(text, match) else "number"
        spans.append((match.start(), match.end(), kind, _number_value(match)))
    return sorted(spans)


def _expand_negations(text: str) -> str:
    """Expand common negative contractions before word tokenization."""
    text = text.lower().replace("’", "'")
    text = re.sub(r"\bwon't\b", "will not", text)
    text = re.sub(r"\bcan't\b", "can not", text)
    return re.sub(r"n't\b", " not", text)


def _words(text: str) -> List[str]:
    """Return lowercase word tokens, including expanded negations."""
    return WORD_PATTERN.findall(_expand_negations(text))


def normalize(text: str) -> str:
    """Lowercase and strip punctuation, retaining canonical fact tokens."""
    pieces = []
    cursor = 0
    for start, end, _, value in _fact_spans(text):
        pieces.extend(_words(text[cursor:start]))
        pieces.append(value)
        cursor = end
    pieces.extend(_words(text[cursor:]))
    return " ".join(pieces)


def extract_numbers(text: str) -> List[str]:
    """Return normalized quantities (years/calendar dates are separate)."""
    return _unique([value for _, _, kind, value in _fact_spans(text) if kind == "number"])


def extract_dates(text: str) -> List[str]:
    """Return ISO dates and bare years as distinct canonical tokens."""
    return _unique([value for _, _, kind, value in _fact_spans(text) if kind == "date"])


def detect_negation(text: str) -> List[str]:
    """Return explicit negative tokens; this does not infer implicit negation."""
    return _unique([word for word in _words(text) if word in NEGATIONS])


def stem(word: str) -> str:
    """Reduce common English inflections without a linguistic dependency."""
    word = IRREGULAR_VERBS.get(word, word)
    if len(word) > 4 and word.endswith("ies"):
        word = word[:-3] + "y"
    elif len(word) > 4 and word.endswith(("sses", "shes", "ches", "xes", "zes")):
        word = word[:-2]
    elif len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        word = word[:-1]
    if len(word) > 5 and word.endswith("ing"):
        word = word[:-3]
        if len(word) > 2 and word[-1] == word[-2]:
            word = word[:-1]
    elif len(word) > 4 and word.endswith("ed"):
        word = word[:-2]
        if len(word) > 2 and word[-1] == word[-2]:
            word = word[:-1]
    if len(word) > 4 and word.endswith("e"):
        word = word[:-1]
    return word


def _without_facts(text: str) -> str:
    """Blank numeric/date spans so mismatched values do not hide evidence."""
    parts = []
    cursor = 0
    for start, end, _, _ in _fact_spans(text):
        parts.append(text[cursor:start])
        parts.append(" ")
        cursor = end
    parts.append(text[cursor:])
    return "".join(parts)


def content_words(text: str) -> Set[str]:
    """Return stemmed, unique content words for overlap calculations."""
    return {stem(word) for word in _words(_without_facts(text))
            if word not in STOPWORDS}


def extract_entities(text: str) -> List[str]:
    """Approximate proper names using capitalization, excluding stopwords."""
    entities = []
    for match in ENTITY_PATTERN.finditer(_without_facts(text)):
        words = [word for word in match.group().split()
                 if word.lower() not in STOPWORDS and word.lower() not in MONTHS]
        if words:
            entities.append(" ".join(words))
    return _unique(entities)


def extract_facts(text: str) -> Facts:
    """Extract the fact types and terms used by both retrieval and comparison."""
    return Facts(extract_numbers(text), extract_dates(text),
                 extract_entities(text), detect_negation(text), content_words(text))


def split_sentences(text: str) -> List[str]:
    """Split on sentence punctuation/newlines, protecting common abbreviations."""
    sentences = []
    start = 0
    for boundary in re.finditer(r"(?<=[.!?])(?:[\"”’)]*)\s+|\n+", text):
        fragment = text[start:boundary.start()].strip()
        # Do not split after titles, initials, or internal month abbreviations.
        tail = re.search(r"([A-Za-z.]+)\.$", fragment)
        if tail and "\n" not in boundary.group():
            abbreviation = tail.group(1).lower()
            if abbreviation in ABBREVIATIONS or re.fullmatch(r"(?:[a-z]\.)*[a-z]", abbreviation):
                continue
        end = boundary.start()
        while end < boundary.end() and text[end] in '\"”’)':
            end += 1
        sentence = text[start:end].strip()
        if sentence:
            sentences.append(sentence)
        start = boundary.end()
    if text[start:].strip():
        sentences.append(text[start:].strip())
    return [sentence for sentence in sentences if _words(sentence) or extract_numbers(sentence)
            or extract_dates(sentence)]


def _looks_like_clause(text: str) -> bool:
    """Heuristically require a subject-like token before a finite verb."""
    words = _words(text)
    verb_stems = {stem(verb) for verb in CLAUSE_VERBS}
    for index, word in enumerate(words[1:], 1):
        # A preposition directly before an -ing word often introduces a noun phrase.
        if words[index - 1] in {"of", "for", "to", "with", "without"}:
            continue
        is_verb = (word in CLAUSE_VERBS or stem(word) in verb_stems
                   or word in IRREGULAR_VERBS
                   or (len(word) > 4 and word.endswith("ed")))
        if is_verb and any(token not in {"a", "an", "the", "and", "but"}
                           for token in words[:index]):
            return True
    return False


def _split_conjunctions(text: str) -> List[str]:
    """Split on and/but only when both sides look like independent clauses."""
    for match in re.finditer(r"\b(?:and|but)\b", text, flags=re.I):
        left = text[:match.start()].strip(" ,")
        right = text[match.end():].strip(" ,")
        if _looks_like_clause(left) and _looks_like_clause(right):
            return _split_conjunctions(left) + _split_conjunctions(right)
    return [text.strip()]


def split_claims(answer: str) -> List[str]:
    """Split answer sentences into independently checkable claims."""
    claims = []
    for sentence in split_sentences(answer):
        for part in sentence.split(";"):
            if part.strip():
                claims.extend(_split_conjunctions(part.strip()))
    return [claim for claim in claims if _words(claim) or extract_numbers(claim)
            or extract_dates(claim)]


def overlap(claim: Set[str], evidence: Set[str]) -> Tuple[float, float]:
    """Return directional claim coverage and symmetric Jaccard similarity."""
    common = len(claim & evidence)
    return (common / len(claim) if claim else 0.0,
            common / len(claim | evidence) if claim | evidence else 0.0)


def detect_antonyms(claim: str, evidence: str) -> List[str]:
    """Detect opposite terms appearing on opposite sides of a comparison."""
    left, right = content_words(claim), content_words(evidence)
    conflicts = []
    for first, second in ANTONYM_PAIRS:
        a, b = stem(first), stem(second)
        # Do not flag text that mentions both sides or repeats the same direction.
        if ((a in left and b in right and a not in right and b not in left)
                or (b in left and a in right and b not in right and a not in left)):
            conflicts.append(f"{first} / {second}")
    return conflicts


def _date_matches(claim_date: str, evidence_date: str) -> bool:
    """A full date supports its year; a year alone cannot support a full date."""
    return claim_date == evidence_date or (
        len(claim_date) == 4 and evidence_date.startswith(claim_date + "-"))


def _date_conflicts(claim_date: str, evidence_dates: List[str]) -> bool:
    """Distinguish a contradictory date from merely less-specific evidence."""
    if any(_date_matches(claim_date, item) for item in evidence_dates):
        return False
    return bool(evidence_dates) and not any(
        len(item) == 4 and claim_date.startswith(item + "-") for item in evidence_dates)


def _number_kind(value: str) -> str:
    """Keep ordinary quantities, percents and percentage points separate."""
    return "%pt" if value.endswith("%pt") else "%" if value.endswith("%") else "number"


def _best_evidence(claim: Facts, references: List[Facts]) -> Tuple[Optional[int], float, float]:
    """Rank sentences by weighted overlap; break ties using matching facts."""
    best_index, best_coverage, best_jaccard = None, 0.0, 0.0
    best_rank = (0.0, 0, 0)
    for index, evidence in enumerate(references):
        coverage, jaccard = overlap(claim.terms, evidence.terms)
        if not coverage:
            continue
        lexical_score = COVERAGE_WEIGHT * coverage + (1 - COVERAGE_WEIGHT) * jaccard
        matches = len(set(claim.numbers) & set(evidence.numbers)) + sum(
            any(_date_matches(value, item) for item in evidence.dates)
            for value in claim.dates)
        agreement = int(bool(claim.negations) == bool(evidence.negations))
        rank = (lexical_score, matches, agreement)
        if rank > best_rank:
            best_index, best_coverage, best_jaccard = index, coverage, jaccard
            best_rank = rank
    return best_index, best_coverage, best_jaccard


def _compare_claim(claim: str, facts: Facts, evidence: Optional[str],
                   evidence_facts: Facts, coverage: float, similarity: float) -> ClaimResult:
    """Apply grounding and contradiction rules to an already retrieved sentence."""
    matched_numbers = [value for value in facts.numbers if value in evidence_facts.numbers]
    missing_numbers = [value for value in facts.numbers if value not in matched_numbers]
    matched_dates = [value for value in facts.dates if any(
        _date_matches(value, item) for item in evidence_facts.dates)]
    missing_dates = [value for value in facts.dates if value not in matched_dates]
    missing_entities = [name for name in facts.entities
                        if not content_words(name) <= evidence_facts.terms]
    same_polarity = bool(facts.negations) == bool(evidence_facts.negations)
    antonyms = detect_antonyms(claim, evidence or "")
    shared_terms = facts.terms & evidence_facts.terms
    strong = (coverage >= CONTRADICTION_COVERAGE and
              len(shared_terms) >= MIN_CONTRADICTION_TERMS)
    # Exact short statements can still disagree (e.g., a one-word approval).
    if shared_terms and facts.terms == evidence_facts.terms:
        strong = True
    # Opposite words replace rather than overlap with one another. Count each
    # detected pair as an aligned term, but require a shared contextual anchor.
    if antonyms and shared_terms and facts.terms:
        aligned_coverage = min(1.0, (len(shared_terms) + len(antonyms)) / len(facts.terms))
        strong = strong or aligned_coverage >= CONTRADICTION_COVERAGE
    reasons = []
    if strong:
        conflicting_numbers = [value for value in missing_numbers if any(
            _number_kind(value) == _number_kind(other) for other in evidence_facts.numbers)]
        conflicting_dates = [value for value in missing_dates
                             if _date_conflicts(value, evidence_facts.dates)]
        if conflicting_numbers:
            reasons.append(f"Different numbers: claim {', '.join(conflicting_numbers)}; "
                           f"evidence {', '.join(evidence_facts.numbers)}.")
        if conflicting_dates:
            reasons.append(f"Different dates/years: claim {', '.join(conflicting_dates)}; "
                           f"evidence {', '.join(evidence_facts.dates)}.")
        if not same_polarity:
            reasons.append("Negation polarity differs (one statement contains an explicit negation).")
        if antonyms:
            reasons.append("Opposite terms: " + ", ".join(antonyms) + ".")

    details = []
    if missing_numbers:
        details.append("Unmatched numbers: " + ", ".join(missing_numbers) + ".")
    if missing_dates:
        details.append("Unmatched dates/years: " + ", ".join(missing_dates) + ".")
    if missing_entities:
        details.append("Unmatched entity terms: " + ", ".join(missing_entities) + ".")
    if not same_polarity:
        details.append("Negation polarity does not match.")
    if antonyms:
        details.append("Potential opposite terms: " + ", ".join(antonyms) + ".")

    if strong and (not same_polarity or antonyms):
        verdict = UNSUPPORTED
        explanation = "The reference directly contradicts the claim in polarity or wording."
    elif evidence is None or coverage < PARTIAL_COVERAGE:
        verdict = UNSUPPORTED
        explanation = "No reference sentence has enough matching content to support this claim."
    elif (coverage >= SUPPORTED_COVERAGE and not missing_numbers and not missing_dates
          and not missing_entities and same_polarity and not antonyms):
        verdict = SUPPORTED
        explanation = "The evidence covers the key terms and all stated numbers and dates; polarity agrees."
    else:
        verdict = PARTIAL
        explanation = "The reference supports some of the claim, but not all of its content or facts."

    explanation += f" Key-term coverage: {coverage:.0%}."
    if details:
        explanation += " " + " ".join(details)
    return ClaimResult(claim, verdict, explanation, evidence, bool(reasons),
                       " ".join(reasons) if reasons else None,
                       matched_numbers, missing_numbers, evidence_facts.numbers,
                       matched_dates, missing_dates, evidence_facts.dates,
                       missing_entities, round(coverage, 4), round(similarity, 4))


def check_answer(reference: str, answer: str) -> Dict[str, Any]:
    """Return a JSON-serializable claim report, overall verdict and missing facts."""
    sentences = split_sentences(reference)
    reference_facts = [extract_facts(sentence) for sentence in sentences]
    results = []
    matched_indices = set()

    for claim in split_claims(answer):
        facts = extract_facts(claim)
        index, coverage, similarity = _best_evidence(facts, reference_facts)
        result = _compare_claim(claim, facts,
                                sentences[index] if index is not None else None,
                                reference_facts[index] if index is not None else extract_facts(""),
                                coverage, similarity)
        results.append(asdict(result))
        # A low-overlap candidate is not considered meaningfully matched.
        if index is not None and coverage >= PARTIAL_COVERAGE:
            matched_indices.add(index)

    missing = [sentence for index, sentence in enumerate(sentences)
               if index not in matched_indices and (
                   reference_facts[index].numbers or reference_facts[index].dates
                   or reference_facts[index].entities)]
    counts = {verdict: sum(item["verdict"] == verdict for item in results)
              for verdict in (SUPPORTED, PARTIAL, UNSUPPORTED)}
    if results and counts[SUPPORTED] == len(results):
        overall = SUPPORTED
    elif not results or counts[UNSUPPORTED] == len(results):
        overall = UNSUPPORTED
    else:
        overall = PARTIAL
    return {
        "overall_verdict": overall,
        "summary": {"total_claims": len(results), "verdict_counts": counts,
                    "contradictions": sum(item["contradiction"] for item in results),
                    "missing_facts": len(missing)},
        "results": results,
        "missing_facts": missing,
    }


def format_report(report: Dict[str, Any]) -> str:
    """Turn the same structured output used by JSON into a readable report."""
    summary = report["summary"]
    lines = ["GROUNDED OR NOT - AI ANSWER CHECKER",
             f"Overall verdict: {report['overall_verdict']}",
             f"Claims: {summary['total_claims']} | Contradictions: {summary['contradictions']}"]
    lines += [f"  {label}: {count}" for label, count in summary["verdict_counts"].items()]
    for index, result in enumerate(report["results"], 1):
        lines += ["", f"Claim {index}: {result['claim']}",
                  f"Verdict: {result['verdict']}",
                  f"Evidence: {result['evidence'] or '(no matching sentence)'}",
                  f"Explanation: {result['explanation']}",
                  f"Contradiction: {'Yes' if result['contradiction'] else 'No'}",
                  f"Reason: {result['contradiction_reason'] or '-'}"]
        for field, label in (
            ("matched_numbers", "Matched numbers"), ("mismatched_numbers", "Unmatched numbers"),
            ("evidence_numbers", "Evidence numbers"), ("matched_dates", "Matched dates/years"),
            ("mismatched_dates", "Unmatched dates/years"), ("evidence_dates", "Evidence dates/years"),
        ):
            lines.append(f"  {label}: {', '.join(result[field]) or '-'}")
    if not report["results"]:
        lines += ["", "No factual claims found in the answer."]
    lines += ["", "Important facts missing from the answer:"]
    lines += [f"  - {fact}" for fact in report["missing_facts"]] or ["  None detected."]
    return "\n".join(lines)


def main() -> None:
    """Run demo cases or check two UTF-8 text files."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, help="Reference text file")
    parser.add_argument("--answer", type=Path, help="AI answer text file")
    parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    parser.add_argument("--demo", action="store_true", help="Run the three demo cases")
    args = parser.parse_args()

    if args.demo:
        if args.reference or args.answer:
            parser.error("--demo cannot be combined with --reference or --answer")
        from examples import EXAMPLES
        demos = [{"name": case["name"], "expected_verdict": case["expected_verdict"],
                  "report": check_answer(case["reference"], case["answer"])} for case in EXAMPLES]
        if args.json:
            print(json.dumps(demos, indent=2, ensure_ascii=False))
        else:
            for demo in demos:
                print(f"\n=== {demo['name']} (expected: {demo['expected_verdict']}) ===")
                print(format_report(demo["report"]))
        return
    if not args.reference or not args.answer:
        parser.error("provide both --reference and --answer, or use --demo")
    try:
        report = check_answer(args.reference.read_text(encoding="utf-8-sig"),
                              args.answer.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError) as error:
        parser.error(f"could not read input: {error}")
    print(json.dumps(report, indent=2, ensure_ascii=False) if args.json
          else format_report(report))


if __name__ == "__main__":
    main()
