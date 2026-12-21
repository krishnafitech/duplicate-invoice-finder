# duplicate-invoice-finder

Finds likely duplicate vendor invoices in a CSV file, scores each pair from 0 to 100 with the reasons, and writes a ranked list for review.

It does not connect to any system. It reads a CSV file you prepare, for example from an accounts payable export, and writes a CSV file.

## What it checks

Every pair of invoices from the same vendor is compared. Vendor names match when they are equal after ignoring case and extra spaces.

- Invoice number: the same (50 points), the same after normalising (50), or similar by a difflib ratio of 0.85 or more (25). Normalising upper-cases the number, removes spaces, dashes and other punctuation, and removes leading zeros from each run of digits, so `INV-00123` and `inv 123` match.
- Amount: the same (35) or within 1 percent (20)
- Date: the same day (20) or within 7 days (15)
- Dates more than 25 days apart take off 20 points when the numbers are not the same, because recurring charges often have the same amount and sequential numbers

The score is capped at 100. Pairs scoring 50 or more are reported, so the same vendor and amount within 7 days is always reported.

## Install

```
pip install -e .
```

## Use

```
dupfind scan examples/invoices.csv --out out
dupfind scan examples/invoices.csv --days 10 --similarity 0.9 --amount-tolerance 0.005 --min-score 60
```

Writes `out/duplicates.csv` with rank, score, both invoices (with their CSV row numbers) and the reasons, and prints the top pairs.

## Input file

Invoices CSV columns: `vendor, invoice_number, invoice_date, amount`

Dates are YYYY-MM-DD. Amounts may use a comma as a thousands separator.

The file in `examples/` is invented sample data.

## Tests

```
pip install pytest
pytest -q
```

## Limits

- Only invoices with the same vendor name are compared. The same vendor under two names or two vendor IDs is missed.
- Every pair within a vendor is compared, so a vendor with tens of thousands of invoices is slow.
- The weights are simple fixed rules, not learned from confirmed duplicates. Tune them with the options.
- A flagged pair is a lead for review, not proof of a duplicate payment.

## License

MIT
