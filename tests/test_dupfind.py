import csv
from datetime import date
from pathlib import Path

from dupfind.cli import main
from dupfind.finder import Invoice, Settings, find_duplicates, normalise_number, score_pair

EX = Path(__file__).resolve().parents[1] / "examples"


def inv(num, d="2026-03-01", amt=100.0, vendor="V", row=2):
    return Invoice(row, vendor, num, date.fromisoformat(d), amt)


def test_normalise_number():
    assert normalise_number("INV-00123") == "INV123"
    assert normalise_number("00 12-3") == "123"
    assert normalise_number("inv 123") == normalise_number("INV123")
    assert normalise_number("000") == "0" and normalise_number("") == ""


def test_exact_duplicate_scores_100():
    p = score_pair(inv("A1"), inv("A1"), Settings())
    assert p.score == 100 and "same invoice number" in p.reasons


def test_normalised_number_match():
    p = score_pair(inv("0042-x"), inv("42 X", d="2026-03-03", amt=55.0), Settings())
    assert "same invoice number after normalising" in p.reasons and p.score == 50 + 15


def test_same_amount_close_date_without_number_match_is_flagged():
    p = score_pair(inv("AB1"), inv("ZZ9", d="2026-03-05"), Settings())
    assert p.score == 50 and p.reasons == ["same amount", "dates 4 days apart"]


def test_near_amount_and_similar_number():
    p = score_pair(inv("LC-2209", amt=842.10), inv("LC-2209A", amt=845.30, d="2026-03-02"), Settings())
    assert any(r.startswith("similar invoice numbers") for r in p.reasons)
    assert any(r.startswith("near-equal amounts") for r in p.reasons)


def test_different_vendors_never_pair_and_vendor_case_is_ignored():
    rows = [inv("A1", vendor="Acme"), inv("A1", vendor="Other", row=3), inv("A1", vendor=" acme ", row=4)]
    pairs = find_duplicates(rows)
    assert len(pairs) == 1 and {pairs[0].a.row, pairs[0].b.row} == {2, 4}


def test_far_apart_same_amount_not_flagged():
    assert find_duplicates([inv("X1"), inv("Y7", d="2026-06-01", row=3)]) == []


def test_recurring_charge_with_sequential_numbers_is_not_flagged():
    p = score_pair(inv("SC10045"), inv("SC10046", d="2026-03-29"), Settings())
    assert p.score == 25 + 35 - 20 and "recurring" in p.reasons[-1]


def test_year_sequence_numbers_match_after_dropping_zeros_of_each_part():
    # Version 0.1.0 joined 2026 and 0045 before dropping zeros, so these did not match.
    p = score_pair(inv("2026-0045"), inv("2026-45", d="2026-04-20"), Settings())
    assert "same invoice number after normalising" in p.reasons and p.score >= 50


def test_weekly_fixed_charge_and_same_day_sites_are_not_flagged():
    # Version 0.1.0 reported every weekly pair (score 75) and every same-day pair (score 80).
    weekly = [inv(f"INV-{5000 + w:05d}", f"2026-03-{1 + 7 * w:02d}", 900.0, row=2 + w) for w in range(4)]
    assert find_duplicates(weekly) == []
    sites = [inv(f"INV-{7000 + k:05d}", "2026-03-01", 12000.0, vendor="Sites", row=10 + k) for k in range(4)]
    assert find_duplicates(sites) == []
    assert len(find_duplicates(weekly, Settings(recurring_min=0))) > 0       # guard off: old behaviour


def test_second_entry_of_a_recurring_invoice_is_still_found():
    weekly = [inv(f"INV-{5000 + w:05d}", f"2026-03-{1 + 7 * w:02d}", 900.0, row=2 + w) for w in range(4)]
    again = inv("inv 5001", "2026-03-09", 900.0, row=9)
    pairs = find_duplicates(weekly + [again])
    assert [(p.a.row, p.b.row) for p in pairs] == [(3, 9)] and pairs[0].score >= 85


def test_cli_end_to_end(tmp_path):
    assert main(["scan", str(EX / "invoices.csv"), "--out", str(tmp_path)]) == 0
    with open(tmp_path / "duplicates.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    assert rows[0]["score"] == "100" and rows[0]["vendor"] == "Blue Harbor Freight"
    scores = [int(r["score"]) for r in rows]
    assert scores == sorted(scores, reverse=True)
    found = {(r["invoice_a"], r["invoice_b"]) for r in rows}
    assert ("INV-00123", "inv 123") in found
    assert ("QOS/2026/0451", "QOS-2026-0415") in found
    assert not any(r["vendor"] == "Summit Cleaning" for r in rows)
