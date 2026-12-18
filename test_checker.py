"""Unit, integration, generalization and command-line regression tests."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from checker import (
    PARTIAL, SUPPORTED, UNSUPPORTED, check_answer, detect_antonyms,
    detect_negation, extract_dates, extract_entities, extract_numbers,
    normalize, overlap, split_claims, split_sentences,
)
from examples import EXAMPLES


@pytest.mark.parametrize("left,right", [
    ("5 million", "5,000,000"),
    ("1,000", "1000"),
    ("40%", "40 percent"),
    ("2.50 million", "2500000"),
    ("0.50", "0.5"),
    ("Jan 5, 2020", "2020-01-05"),
    ("January 5th, 2020", "5 January 2020"),
    ("Feb. 29, 2024", "2024-02-29"),
])
def test_normalization(left, right):
    assert normalize(left) == normalize(right)


def test_normalization_punctuation_and_exact_decimal():
    assert normalize("HELLO, world!") == "hello world"
    assert extract_numbers("Costs -3.5, 2.5 billion, and 4 percentage points.") == [
        "-3.5", "2500000000", "4%pt"]


def test_date_and_year_extraction():
    sentence = "The event was in 1998 and returned on Jan 5, 2020 with 40 guests."
    assert extract_dates(sentence) == ["1998", "2020-01-05"]
    assert extract_numbers(sentence) == ["40"]


def test_invalid_calendar_date_is_not_a_full_date():
    assert "2023-02-29" not in extract_dates("February 29, 2023")


@pytest.mark.parametrize("text,expected", [
    ("It is not open.", ["not"]),
    ("No evidence was found.", ["no"]),
    ("They never agreed.", ["never"]),
    ("It isn't open.", ["not"]),
    ("It can’t start without a key.", ["not", "without"]),
    ("None arrived.", ["none"]),
    ("The shipment arrived.", []),
    ("The notebook was available.", []),
])
def test_negation(text, expected):
    assert detect_negation(text) == expected


def test_entity_extraction():
    assert "Northstar Labs" in extract_entities("Northstar Labs opened in 2021.")


def test_sentence_splitting_keeps_decimal_and_month():
    assert split_sentences("Dr. Rao paid 3.5 dollars. It opened Jan. 5, 2020.") == [
        "Dr. Rao paid 3.5 dollars.", "It opened Jan. 5, 2020."]


def test_claim_splitting_compound_clauses():
    assert split_claims("A shop opened in 2020; it has 20 staff and it sells books but it closes early.") == [
        "A shop opened in 2020", "it has 20 staff", "it sells books", "it closes early."]


def test_claim_splitting_does_not_split_list():
    sentence = "The factory makes bolts, screws and nuts."
    assert split_claims(sentence) == [sentence]


def test_claim_splitting_does_not_split_shared_subject():
    sentence = "The shop sells books and offers discounts."
    assert split_claims(sentence) == [sentence]


@pytest.mark.parametrize("left,right", [
    ("Revenue increased.", "Revenue decreased."),
    ("The delivery happened before noon.", "The delivery happened after noon."),
    ("The first test succeeded.", "The last test succeeded."),
    ("The price is higher.", "The price is lower."),
    ("The activity was allowed.", "The activity was banned."),
    ("The rate rose.", "The rate fell."),
])
def test_detect_antonyms(left, right):
    assert detect_antonyms(left, right)


def test_antonyms_mention_both_directions():
    assert not detect_antonyms("The range has a minimum and maximum.", "The range has a maximum and minimum.")


def test_overlap():
    coverage, jaccard = overlap({"plant", "power"}, {"plant", "power", "solar"})
    assert coverage == 1.0
    assert jaccard == pytest.approx(2 / 3)


@pytest.mark.parametrize("case", EXAMPLES, ids=[case["name"] for case in EXAMPLES])
def test_demo_examples(case):
    report = check_answer(case["reference"], case["answer"])
    assert report["overall_verdict"] == case["expected_verdict"]
    assert report["results"][0]["verdict"] == case["expected_verdict"]


@pytest.mark.parametrize("reference,answer,expected", [
    ("The Berlin Wall fell in 1989. Its opening was broadcast on television.",
     "The Berlin Wall fell in 1989.", SUPPORTED),
    ("The Atlas S2 tablet has 8 GB of RAM and a 12 inch screen.",
     "The Atlas S2 tablet has 16 GB of RAM.", PARTIAL),
    ("The greenhouse contains 120 tomato plants.", "The greenhouse contains 120 tomato plants.", SUPPORTED),
    ("The clinic offers morning appointments.", "The river flows through a canyon.", UNSUPPORTED),
])
def test_generalization(reference, answer, expected):
    assert check_answer(reference, answer)["overall_verdict"] == expected


def test_negation_mismatch():
    item = check_answer("The committee approved the permit.",
                        "The committee did not approve the permit.")["results"][0]
    assert item["verdict"] == UNSUPPORTED
    assert item["contradiction"] is True
    assert "negation" in item["contradiction_reason"].lower()


def test_short_negation_mismatch():
    item = check_answer("Approved.", "Not approved.")["results"][0]
    assert item["contradiction"] is True
    assert item["verdict"] == UNSUPPORTED


def test_short_antonym_contradiction():
    item = check_answer("Revenue decreased.", "Revenue increased.")["results"][0]
    assert item["contradiction"] is True
    assert item["verdict"] == UNSUPPORTED
    assert "Opposite terms" in item["contradiction_reason"]


def test_year_mismatch():
    item = check_answer("The Stone Bridge opened in 1999.",
                        "The Stone Bridge opened in 2001.")["results"][0]
    assert item["verdict"] == PARTIAL
    assert item["contradiction"] is True
    assert item["mismatched_dates"] == ["2001"]
    assert item["evidence_dates"] == ["1999"]


def test_numeric_contradiction_fields():
    item = check_answer("The garden has 40 rose bushes.",
                        "The garden has 60 rose bushes.")["results"][0]
    assert item["verdict"] == PARTIAL
    assert item["contradiction"]
    assert item["matched_numbers"] == []
    assert item["mismatched_numbers"] == ["60"]
    assert item["evidence_numbers"] == ["40"]


def test_absent_number_not_a_contradiction():
    item = check_answer("The office employs engineers.",
                        "The office employs 10 engineers.")["results"][0]
    assert item["verdict"] == PARTIAL
    assert not item["contradiction"]


def test_exact_number_formats_supported():
    item = check_answer("The fund received 5 million dollars.",
                        "The fund received 5,000,000 dollars.")["results"][0]
    assert item["verdict"] == SUPPORTED
    assert item["matched_numbers"] == ["5000000"]


def test_specific_date_supports_year():
    item = check_answer("The Stone Bridge opened on Jan 5, 2020.",
                        "The Stone Bridge opened in 2020.")["results"][0]
    assert item["verdict"] == SUPPORTED
    assert item["matched_dates"] == ["2020"]


def test_year_cannot_support_specific_date():
    item = check_answer("The Stone Bridge opened in 2020.",
                        "The Stone Bridge opened on Jan 5, 2020.")["results"][0]
    assert item["verdict"] == PARTIAL
    assert not item["contradiction"]


def test_full_date_mismatch():
    item = check_answer("The Stone Bridge opened on Jan 5, 2020.",
                        "The Stone Bridge opened on Jan 6, 2020.")["results"][0]
    assert item["verdict"] == PARTIAL
    assert item["contradiction"]
    assert item["mismatched_dates"] == ["2020-01-06"]


def test_wrong_entity_is_not_supported():
    item = check_answer("Alice designed a new battery.",
                        "Bob designed a new battery.")["results"][0]
    assert item["verdict"] != SUPPORTED
    assert "Bob" in item["missing_entities"]


def test_empty_answer():
    report = check_answer("City Hall opened in 2000.", "   ")
    assert report["results"] == []
    assert report["summary"]["total_claims"] == 0
    assert report["missing_facts"] == ["City Hall opened in 2000."]


def test_empty_reference():
    item = check_answer("", "The battery holds 8 cells.")["results"][0]
    assert item["verdict"] == UNSUPPORTED
    assert item["evidence"] is None
    assert item["contradiction"] is False


def test_both_empty():
    report = check_answer("", "")
    assert report["overall_verdict"] == UNSUPPORTED
    assert report["missing_facts"] == []


def test_compound_claim_mixed_support():
    report = check_answer("The factory produces 40 bicycles.",
                          "The factory produces 40 bicycles and it flies spacecraft.")
    assert [item["verdict"] for item in report["results"]] == [SUPPORTED, UNSUPPORTED]
    assert report["overall_verdict"] == PARTIAL


def test_missing_facts_only_unmatched_factual_sentences():
    reference = "The workshop has 20 tools. Maria manages the workshop. it is useful."
    report = check_answer(reference, "The workshop has 20 tools.")
    assert report["missing_facts"] == ["Maria manages the workshop."]


def test_weak_overlap_does_not_flag_contradiction():
    item = check_answer("The train transported 30 passengers.",
                        "The train museum sold 100 ancient artifacts.")["results"][0]
    assert item["verdict"] == UNSUPPORTED
    assert not item["contradiction"]


def test_best_evidence_tie_prefers_matching_numbers():
    ref = "The tank holds 50 liters. The tank holds 60 liters."
    item = check_answer(ref, "The tank holds 60 liters.")["results"][0]
    assert item["evidence"] == "The tank holds 60 liters."
    assert item["verdict"] == SUPPORTED


def test_cli_text_and_json(tmp_path):
    reference = tmp_path / "reference.txt"
    answer = tmp_path / "answer.txt"
    reference.write_text("The farm has 40 cows.", encoding="utf-8")
    answer.write_text("The farm has 40 cows.", encoding="utf-8")
    command = [sys.executable, str(Path(__file__).with_name("checker.py")),
               "--reference", str(reference), "--answer", str(answer)]
    text = subprocess.run(command, capture_output=True, text=True, check=True).stdout
    assert "Overall verdict: Supported" in text
    raw = subprocess.run(command + ["--json"], capture_output=True, text=True, check=True).stdout
    assert json.loads(raw) == check_answer(reference.read_text(), answer.read_text())


def test_cli_demo_json():
    command = [sys.executable, str(Path(__file__).with_name("checker.py")), "--demo", "--json"]
    raw = subprocess.run(command, capture_output=True, text=True, check=True).stdout
    assert all(case["report"]["overall_verdict"] == case["expected_verdict"]
               for case in json.loads(raw))


def test_cli_missing_arguments():
    result = subprocess.run([sys.executable, str(Path(__file__).with_name("checker.py"))],
                            capture_output=True, text=True)
    assert result.returncode == 2
    assert "provide both" in result.stderr


def test_four_digit_quantity_is_not_a_year():
    ref = "The factory employs 2,000 workers."
    answer = "The factory employs 2000 workers."
    item = check_answer(ref, answer)["results"][0]
    assert item["verdict"] == SUPPORTED
    assert item["matched_numbers"] == ["2000"]
    assert item["matched_dates"] == []


def test_year_before_plural_subject():
    assert extract_dates("In 2020 sales increased.") == ["2020"]
