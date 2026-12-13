# expense-ledger

A tiny personal expense tracker with no database and no accounts. Your
data lives in one plain CSV file that you can open in any spreadsheet
app, back up, or move between machines.

No dependencies beyond Python 3.8+.

## Usage

```sh
# Add entries (date defaults to today)
python3 expense_ledger.py add 12.50 food --note "lunch"
python3 expense_ledger.py add 500 salary --type income --date 2026-12-01

# See where the money went this month
python3 expense_ledger.py summary --month 2026-12 --currency KWD

# Check against a budget
python3 expense_ledger.py summary --month 2026-12 --budget 200 --currency KWD

# List entries, optionally filtered
python3 expense_ledger.py list --month 2026-12
python3 expense_ledger.py list --type income

# Which months have entries
python3 expense_ledger.py months

# Keep separate ledgers
python3 expense_ledger.py --file work.csv add 30 hardware
```

## The file format

`ledger.csv` (created on first `add`):

```
date,type,amount,category,note
2026-12-01,expense,12.50,food,lunch
```

Amounts use exact decimal arithmetic, so `15.5 + 20` is `35.5`, never
`35.500000000004`. The tool refuses to open a CSV whose header does not
match, so it will not silently mangle another file.

## Development

```sh
python3 -m unittest test_expense_ledger -v
```

## Status

Initial release.

## License

MIT. See LICENSE.
