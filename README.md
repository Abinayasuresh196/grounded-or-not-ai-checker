# Grounded or Not – AI Answer Checker

**Take-home assignment | Generative AI Engineer | ID8NXT**

## Quick start — one command

Run this in the extracted project root (the folder containing app.py):

```powershell
python app.py
```

The Python server serves the **prebuilt React dashboard** and opens your
default browser automatically at http://127.0.0.1:8000 (or another free port
if 8000 is occupied). Paste or upload reference and answer text, load one
of the three demos, and click Analyze answer.

No npm install, Node.js, Python package install, Internet access, or API key
is required to run the packaged dashboard. The checker uses only the Python
3.9+ standard library. If a browser is not opened automatically, open the
printed local URL manually. Press Ctrl+C in the terminal to stop the server.

For a custom port or to disable automatic browser opening:

```powershell
python app.py --port 8080 --no-browser
```

### React dashboard

The interface uses mocha brown, champagne gold and burnt amber with
editorial typography, a perspective-projected animated particle sphere,
orbiting nodes, subtle motion and responsive layouts. Animation respects
the operating system's reduced-motion preference. Use the browser to:

- Enter or upload plain-text/Markdown reference and answer documents.
- Load any of the three original demos.
- Inspect overall verdict, claim-level results, evidence and contradiction reasons.
- Expand fact comparisons to see number/date matches and similarity.
- Filter results by verdict, inspect missing facts and download JSON.

The original checker.py is unchanged. app.py sends user input to
check_answer() through a local JSON endpoint. The dashboard is served by
Python's built-in HTTP server; no Flask, FastAPI or paid API is used.
The prebuilt font and React assets are local, so no external CDN is needed.

### Frontend development (optional)

Editable React components, CSS, Vite configuration and npm lockfile are
included in frontend/. Node.js is necessary only to change and rebuild
the frontend. Vite requires Node 20.19+ or Node 22.12+.

```powershell
cd frontend
npm ci
npm run build
cd ..
python app.py
```

For live editing, keep `python app.py --no-browser` running in one terminal
(on port 8000) and run `npm run dev` inside frontend/ in another. Vite
proxies API calls to the local Python server. The packaged prebuilt bundle
is in frontend/dist/ and must be retained for one-command execution.

### Local JSON API

| Endpoint | Method | Response |
| --- | --- | --- |
| /api/health | GET | Engine readiness |
| /api/examples | GET | The three example references and answers |
| /api/check | POST | The complete structured checker report |

For POST /api/check, send Content-Type: application/json with
`{"reference":"your source text","answer":"your AI answer"}`.
Invalid requests receive JSON error responses. Each field is limited
to 100,000 characters. The server is intended for local use, not public
production deployment.



## Project overview

Grounded or Not checks whether the factual claims in an AI-generated answer
are supported by a supplied reference document. It uses deterministic rules,
rather than asking another language model to judge the answer. No internet
connection, model, API key or paid service is required.

It evaluates grounding against the supplied reference, **not truth in the
outside world**. An incorrect reference can therefore produce a Supported
verdict.

## Features

- Splits an answer into sentences and independent compound clauses.
- Normalizes quantities, percentages, years and dates.
- Extracts numbers, dates, capitalized entity candidates and explicit negation.
- Retrieves one best-matching reference sentence for each claim.
- Calculates content-word coverage and Jaccard similarity using sets.
- Returns Supported, Partially Supported or Not Supported, with an explanation
  and original evidence.
- Reports contradiction flags separately from verdicts, including conflicts
  involving numbers, dates, negation and common antonyms.
- Reports important unmatched reference sentences as missing facts.
- Provides a Python function, human-readable CLI and JSON output.
- Includes three original fictional demonstrations and a pytest test suite.

## Project structure

```text
grounded-or-not-react/
├── app.py              # One-command local web server
├── checker.py          # Original checker and CLI
├── examples.py         # Three original demo cases
├── test_checker.py     # Original 62 automated tests
├── test_web.py         # 12 local API and asset integration tests
├── requirements.txt   # pytest only (testing)
├── README.md
└── frontend/
    ├── src/
    │   ├── App.jsx      # React dashboard and result components
    │   ├── Orb.jsx      # Animated Canvas 3D-style model
    │   ├── main.jsx
    │   └── styles.css
    ├── public/favicon.svg
    ├── index.html
    ├── package.json
    ├── package-lock.json
    ├── vite.config.js
    ├── THIRD_PARTY_NOTICES.txt
    └── dist/           # Bundled frontend for Python-only launch
```

## Installation

Use Python 3.9 or newer. Open a terminal in the extracted project folder.

### Windows (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If PowerShell blocks activation, use the virtual environment's Python directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -v
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

The checker itself uses only the Python standard library. pytest is needed
only to run the tests; it is not imported by checker.py. pip selects a pytest
release compatible with the installed Python version.

## How to run

### Python function

```python
from checker import check_answer, format_report

reference = "The Cedar Solar Plant produces 40% of the district's electricity."
answer = "The Cedar Solar Plant produces 60% of the district's electricity."

report = check_answer(reference, answer)

print(report["overall_verdict"])
print(report["results"][0]["contradiction"])
print(format_report(report))
```

`check_answer(reference, answer)` accepts two strings and returns a
JSON-serializable dictionary containing:

| Key | Meaning |
| --- | --- |
| `overall_verdict` | Answer-level verdict derived from claim verdicts |
| `summary` | Claim counts by verdict, contradiction count and missing-fact count |
| `results` | Individual claim results |
| `missing_facts` | Original reference sentences with factual data that were not meaningfully matched |

Each item in `results` includes `claim`, `verdict`, `explanation`, `evidence`
(null if no sentence overlaps), `contradiction`, `contradiction_reason`,
`matched_numbers`, `mismatched_numbers`, `evidence_numbers`, `matched_dates`,
`mismatched_dates`, `evidence_dates`, `missing_entities`, `coverage` and
`similarity`. The mismatched fields list claim values that were not found in
the evidence, whether conflicting or simply absent. Dates and years use
canonical strings; percentages retain their units.

### Command-line interface

Create two UTF-8 text files called ref.txt and ans.txt (using the example
below or any reference and answer you want).

```bash
python checker.py --reference ref.txt --answer ans.txt
python checker.py --reference ref.txt --answer ans.txt --json
python checker.py --reference ref.txt --answer ans.txt --json > report.json
```

Run all three included demos without creating input files:

```bash
python checker.py --demo
python checker.py --demo --json
python checker.py --help
```

Missing arguments and unreadable files produce a helpful CLI error and
nonzero exit code. Successful evaluations exit normally regardless of the
verdict, because a Not Supported claim is a valid assessment result.

## Example input and output

**ref.txt**

```text
The Cedar Solar Plant produces 40% of the district's electricity.
```

**ans.txt**

```text
The Cedar Solar Plant produces 60% of the district's electricity.
```

Run `python checker.py --reference ref.txt --answer ans.txt`.

Actual text output from the tool:

```text
GROUNDED OR NOT - AI ANSWER CHECKER
Overall verdict: Partially Supported
Claims: 1 | Contradictions: 1
  Supported: 0
  Partially Supported: 1
  Not Supported: 0

Claim 1: The Cedar Solar Plant produces 60% of the district's electricity.
Verdict: Partially Supported
Evidence: The Cedar Solar Plant produces 40% of the district's electricity.
Explanation: The reference supports some of the claim, but not all of its content or facts. Key-term coverage: 100%. Unmatched numbers: 60%.
Contradiction: Yes
Reason: Different numbers: claim 60%; evidence 40%.
  Matched numbers: -
  Unmatched numbers: 60%
  Evidence numbers: 40%
  Matched dates/years: -
  Unmatched dates/years: -
  Evidence dates/years: -

Important facts missing from the answer:
  None detected.
```

The core topic is supported, but the percentage is not. The contradiction
flag is true because the best evidence supplies a different percentage.
This is deliberately **Partially Supported**, rather than inventing a fourth
verdict. The JSON option presents the same facts in structured form.

## How verdicts are decided

### Pipeline

```text
Reference document + AI answer
             |
             v
  Sentence / claim splitting
             |
             v
  Normalize and extract facts
             |
             v
  Remove stopwords + light stemming
             |
             v
  Retrieve best reference sentence
             |
             v
  Compare numbers, dates, entities,
   negation and antonym pairs
             |
             v
  Verdict + explanation + contradiction
         + missing facts
             |
             v
       Text or JSON report
```

1. **Normalization and splitting.** The sentence splitter uses regular
   expressions and protects common abbreviations. Semicolons divide claims;
   and/but divide only when both sides appear to have a subject and verb.
   Normalization lowercases text, removes ordinary punctuation and preserves
   canonical factual tokens: 1,000 → 1000; 5 million → 5000000;
   40 percent → 40%; Jan 5, 2020 → 2020-01-05. Exact Decimal arithmetic
   avoids floating-point rounding on quantities. ISO and English calendar
   dates are supported; bare years use a range and context heuristic.

2. **Feature extraction.** Regex finds normalized numbers and dates;
   capitalization supplies approximate entity candidates. The checker
   expands negative contractions and looks for not, no, never, without
   and none. Content words are lowercased, filtered through a stopword set,
   and lightly stemmed. Numeric/date tokens and negations are removed from
   lexical retrieval so an incorrect value or polarity does not mask
   relevant evidence.

3. **Evidence retrieval.** Precompute facts for the reference sentences.
   For each claim, compare its unique stemmed content-word set C with each
   evidence set E:

   ```text
   coverage = |C intersect E| / |C|
   Jaccard  = |C intersect E| / |C union E|
   retrieval score = 0.70 * coverage + 0.30 * Jaccard
   ```

   Zero denominators give zero. Coverage is directional: the evidence can
   contain extra facts without being penalized heavily. The highest scoring
   sentence is selected; exact ties favor matching numbers/dates, then
   matching polarity, then the earliest reference sentence.

4. **Fact comparison.** Every claim number and date must match for full
   support. A full date can support its year, but a year cannot support a
   particular day. Percentages and percentage points are distinct.
   Entity candidate terms must occur in the evidence. Compare negation
   presence/absence and look for explicit antonym pairs in opposite
   statements.

5. **Verdict logic.** Thresholds are named constants in checker.py:

   | Verdict or check | Decision |
   | --- | --- |
   | Supported | Coverage >= 80%, all stated numbers/dates and entity terms match, polarity agrees, no antonym conflict |
   | Partially Supported | Coverage >= 40% but some claim terms or facts are missing/different, unless wording directly contradicts |
   | Not Supported | Coverage below 40%, no matching evidence, or a strong polarity/antonym contradiction |
   | Contradiction (flag) | Coverage >= 60% and at least two shared terms, with a conflicting number/date, polarity or antonym |

   For short claims with identical content-word sets, contradiction checks
   also apply. Antonym comparisons can count opposite terms as aligned for
   the strong-overlap check when at least one contextual term is shared.
   Missing numerical evidence alone does not prove a contradiction. A date
   that is only less specific is also not necessarily contradictory.
   Numeric/date conflicts with enough contextual support are Partially
   Supported plus contradiction=True; direct polarity or antonym conflicts
   are Not Supported plus contradiction=True.

6. **Missing facts.** Mark a reference sentence as matched when selected
   by a claim with at least 40% coverage. An unmatched sentence containing
   a number, date or capitalized entity candidate is reported. This is
   sentence-level coverage, not a requirement that the answer reproduce
   every statement.

7. **Overall verdict.** All supported claims give Supported. All unsupported
   claims, or no claims, give Not Supported. Mixed verdicts or any partially
   supported result give Partially Supported. Missing facts are separately
   reported and do not downgrade the grounding of claims already stated.

## Testing instructions

```bash
pytest -v
# Alternative, especially when pytest is not on PATH:
python -m pytest -v
```

The suite covers:

- Equivalent number formats, percentages, signed decimals, dates and years.
- Negative contractions, antonyms, capitalization and clause boundaries.
- All three demo cases.
- Additional independent history, product-specification, agriculture and
  unrelated-domain cases.
- Negation/antonym contradictions, wrong year/day, numeric conflicts and
  absent facts.
- Empty input, mixed compound claims, wrong entity, evidence ranking,
  missing-facts reporting, text and JSON CLI modes, error handling.

**Verification:** 74 tests passed (62 original checker tests and 12 web
integration cases) under Python 3.12.16 and pytest 9.2.0 with third-party
plugin autoload disabled. The React production build completed successfully.
Headless Chromium desktop (1440 × 900) and mobile (390 × 844) testing
verified demo analysis, claim details, missing facts, verdict filtering,
JSON download, file upload, clear, method dialog and responsive width.
The original CLI demo works in both text and JSON modes. Python 3.9 syntax
compatibility was checked using the standard-library AST parser; a Python
3.9 interpreter was not available for runtime testing.

## Limitations

- This is not semantic understanding. Paraphrases, synonyms and reordered
  relationships can be marked Not Supported or incorrectly supported;
  lexical overlap is not logical entailment.
- No pronoun or cross-sentence resolution: a fact spanning several
  reference sentences may be missed.
- Rule-based negation and antonym handling misses subtle cases, scope,
  double negation, and context-dependent opposites.
- The thresholds are heuristics, not calibrated confidence scores. Very
  short or very long claims may be misjudged, including numeric-only claims.
- Claim splitting may fail on unusual grammar, ellipses, abbreviations,
  unusual conjunctions or implicit/shared subjects.
- Capitalization is not a true named-entity recognizer. Sentence-initial
  common nouns may be counted as entities, and lowercase names can be missed.
- Year versus four-digit quantity classification is approximate; spelled-out
  numbers, ambiguous numeric date formats, currency conversion, ranges,
  measurement conversion, and number-to-entity binding are not fully handled.
  A sentence containing the same numbers attached to different subjects
  can look grounded even when it is not.
- Evidence retrieval evaluates one sentence per claim rather than combining
  multiple sources or resolving contradictions inside the reference itself.
- Missing facts are approximate, not a measure of overall answer completeness.
  A matched sentence may still contain unmentioned details.
- The reference is treated as the ground truth; there is no independent
  verification of its reliability.

## Design notes and interview talking points

- **Deterministic baseline:** identical inputs produce identical outputs,
  without cost, randomness, external models, data transfer or API dependency.
- **Two-stage design:** separate lexical retrieval from factual comparison
  to find the right topic even when a value is incorrect.
- **Explainability:** original evidence, normalized matched/unmatched values,
  overlap scores and contradiction reasons make each result auditable.
- **Grounding vs. completeness:** an answer can state one supported claim
  while omitting another important reference fact.
- **Future improvements:** richer unit-aware extraction, subject/relation
  matching, multi-sentence evidence, configurable threshold calibration and
  a larger labeled evaluation benchmark. These are not implemented.

