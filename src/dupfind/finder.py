"""Pair up invoices from the same vendor and score how likely each pair is a duplicate."""
from __future__ import annotations

import csv
import difflib
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from itertools import combinations
from pathlib import Path

COLUMNS = ["vendor", "invoice_number", "invoice_date", "amount"]


@dataclass(frozen=True)
class Invoice:
    row: int
    vendor: str
    invoice_number: str
    invoice_date: date
    amount: float


@dataclass
class Settings:
    days: int = 7                 # dates this many days apart or less count as close
    similarity: float = 0.85      # difflib ratio for "similar" invoice numbers
    amount_tolerance: float = 0.01  # relative difference for "near-equal" amounts (1 percent)
    min_score: int = 50
    far_days: int = 25            # dates further apart than this lower the score unless numbers match
    recurring_min: int = 4        # a vendor amount on this many different invoice numbers is a recurring charge


@dataclass
class Pair:
    a: Invoice
    b: Invoice
    score: int
    reasons: list[str] = field(default_factory=list)


def normalise_number(text: str) -> str:
    """Upper case, drop spaces and punctuation such as dashes, and drop leading zeros of each number."""
    s = re.sub(r"[^0-9A-Za-z]", "", text).upper()
    return re.sub(r"(?<![0-9])0+(?=[0-9])", "", s)


def normalise_number_by_part(text: str) -> str:
    """Drop leading zeros of each part before removing punctuation, so 2026-0045 and 2026-45 match.

    normalise_number removes punctuation first, which joins 2026 and 0045 into one
    number and keeps the zeros. Two numbers count as the same when either form matches.
    """
    s = re.sub(r"(?<![0-9])0+(?=[0-9])", "", text)
    return re.sub(r"[^0-9A-Za-z]", "", s).upper()


def normalise_vendor(text: str) -> str:
    return " ".join(text.lower().split())


def read_invoices(path: str | Path) -> list[Invoice]:
    out = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"missing columns: {', '.join(missing)}")
        for n, r in enumerate(reader, start=2):
            try:
                out.append(Invoice(n, r["vendor"].strip(), r["invoice_number"].strip(),
                                   date.fromisoformat(r["invoice_date"].strip()),
                                   float(r["amount"].replace(",", ""))))
            except ValueError as e:
                raise ValueError(f"row {n}: {e}") from None
    return out


def score_pair(a: Invoice, b: Invoice, s: Settings, recurring: int = 0) -> Pair:
    """Score 0-100 from invoice number, amount and date signals.

    Number: same 50, similar 25. Amount: same 35, near-equal 20.
    Date: same day 20, within `days` 15. When `recurring` is set (the number of
    invoice numbers this vendor has at this amount), the same amount adds nothing
    unless the numbers are also the same. Dates more than `far_days` apart take
    off 20 when the numbers are not the same, because recurring charges often
    have the same amount and sequential numbers.
    """
    score, reasons = 0, []
    na, nb = normalise_number(a.invoice_number), normalise_number(b.invoice_number)
    same_number = False
    if a.invoice_number == b.invoice_number:
        score, same_number = 50, True
        reasons.append("same invoice number")
    elif na and (na == nb or normalise_number_by_part(a.invoice_number) == normalise_number_by_part(b.invoice_number)):
        score, same_number = 50, True
        reasons.append("same invoice number after normalising")
    else:
        ratio = difflib.SequenceMatcher(None, na, nb).ratio() if na and nb else 0.0
        if ratio >= s.similarity:
            score += 25
            reasons.append(f"similar invoice numbers (ratio {ratio:.2f})")

    if a.amount == b.amount and recurring and not same_number:
        # Rent, a weekly service or several sites billed alike: the same amount is expected.
        reasons.append(f"same amount, not counted: this vendor has it on {recurring} invoice numbers")
    elif a.amount == b.amount:
        score += 35
        reasons.append("same amount")
    else:
        base = max(abs(a.amount), abs(b.amount))
        diff = abs(a.amount - b.amount) / base if base else 0.0
        if diff <= s.amount_tolerance:
            score += 20
            reasons.append(f"near-equal amounts ({diff:.2%} apart)")

    gap = abs((a.invoice_date - b.invoice_date).days)
    if gap == 0:
        score += 20
        reasons.append("same date")
    elif gap <= s.days:
        score += 15
        reasons.append(f"dates {gap} day{'s' if gap > 1 else ''} apart")
    elif gap > s.far_days and not same_number:
        score -= 20
        reasons.append(f"dates {gap} days apart, may be a recurring charge")
    return Pair(a, b, max(0, min(score, 100)), reasons)


def find_duplicates(invoices: list[Invoice], s: Settings | None = None) -> list[Pair]:
    """Compare every pair within each vendor and return pairs at or above min_score, best first."""
    s = s or Settings()
    by_vendor: dict[str, list[Invoice]] = defaultdict(list)
    for inv in invoices:
        by_vendor[normalise_vendor(inv.vendor)].append(inv)
    pairs = []
    for group in by_vendor.values():
        numbers: dict[float, set[str]] = defaultdict(set)
        for inv in group:
            numbers[inv.amount].add(normalise_number(inv.invoice_number))
        for a, b in combinations(group, 2):
            n = len(numbers[a.amount])
            p = score_pair(a, b, s, n if 0 < s.recurring_min <= n else 0)
            if p.score >= s.min_score:
                pairs.append(p)
    pairs.sort(key=lambda p: (-p.score, normalise_vendor(p.a.vendor), p.a.row, p.b.row))
    return pairs


def write_pairs(path: str | Path, pairs: list[Pair]) -> None:
    cols = ["rank", "score", "vendor", "row_a", "invoice_a", "date_a", "amount_a",
            "row_b", "invoice_b", "date_b", "amount_b", "reasons"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for i, p in enumerate(pairs, start=1):
            w.writerow([i, p.score, p.a.vendor, p.a.row, p.a.invoice_number, p.a.invoice_date.isoformat(),
                        f"{p.a.amount:.2f}", p.b.row, p.b.invoice_number, p.b.invoice_date.isoformat(),
                        f"{p.b.amount:.2f}", "; ".join(p.reasons)])
