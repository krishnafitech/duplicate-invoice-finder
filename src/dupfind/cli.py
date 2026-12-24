"""Find and score likely duplicate vendor invoices in a CSV file."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .finder import Settings, find_duplicates, read_invoices, write_pairs


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="dupfind", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan", help="scan an invoices CSV and write ranked duplicate pairs")
    s.add_argument("invoices")
    s.add_argument("--days", type=int, default=7, help="max days apart for close dates (default 7)")
    s.add_argument("--similarity", type=float, default=0.85, help="difflib ratio for similar numbers")
    s.add_argument("--amount-tolerance", type=float, default=0.01, help="relative gap for near-equal amounts")
    s.add_argument("--min-score", type=int, default=50)
    s.add_argument("--far-days", type=int, default=25, help="dates further apart lower the score")
    s.add_argument("--recurring-min", type=int, default=4,
                   help="a vendor amount on this many invoice numbers is a recurring charge (0 turns the guard off)")
    s.add_argument("--top", type=int, default=10, help="pairs to print")
    s.add_argument("--out", default="out")
    a = p.parse_args(argv)

    try:
        invoices = read_invoices(a.invoices)
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    pairs = find_duplicates(invoices, Settings(a.days, a.similarity, a.amount_tolerance, a.min_score, a.far_days,
                                               a.recurring_min))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    write_pairs(out / "duplicates.csv", pairs)
    for i, pr in enumerate(pairs[: a.top], start=1):
        print(f"{i:>3} {pr.score:>3} {pr.a.vendor}: {pr.a.invoice_number} / {pr.b.invoice_number} - {'; '.join(pr.reasons)}")
    print(f"{len(invoices)} invoices, {len(pairs)} likely duplicate pairs -> {out / 'duplicates.csv'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
