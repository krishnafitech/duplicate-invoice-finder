# Changelog

## 0.2.0

- Recurring charge guard. When a vendor has the same amount on 4 or more different invoice numbers, the same amount no longer adds points unless the invoice numbers are also the same. Tested on 20 synthetic ledgers of about 4,400 invoices: version 0.1.0 reported about 1,880 pairs per ledger, and 91 percent of them were weekly fixed charges or several sites billed the same amount on one day. The 25-day rule only covered monthly charges.
- Invoice numbers now also match when they are the same after dropping the leading zeros of each part, so `2026-0045` and `2026-45` match. Before, punctuation was removed first, which joined the two parts and kept the zeros.
- New option `--recurring-min`. Three new tests.

## 0.1.0

- First version.
