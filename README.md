# expense-ledger

A dependency-free personal expense tracker with monthly reports and category
budgets. Data is stored in `~/.expense-ledger/ledger.json`.

## Requirements

- Python 3.9+ (standard library only)

## Quick start

```powershell
python expense_ledger.py add 42.50 -c food -n "Lunch"
python expense_ledger.py add 1200 -c rent -d 2026-12-01
python expense_ledger.py budget food=300 rent=1200
python expense_ledger.py report --month 2026-12
python expense_ledger.py export -o expenses.csv
```

## Commands

| Command | Description |
| :--- | :--- |
| `add AMOUNT [-c CATEGORY] [-n NOTE] [-d YYYY-MM-DD]` | Record an expense. |
| `list [--month YYYY-MM] [-c CATEGORY] [-n N]` | List recent expenses with a total. |
| `report [--month YYYY-MM]` | Per-category totals vs budget. |
| `budget CATEGORY=AMOUNT ...` | Set budgets; use `0` to remove one. |
| `categories` | List categories in use and their budgets. |
| `export [--format csv|json] [-o FILE]` | Export all records. |

## Configuration

Set `EXPENSE_LEDGER_HOME` to move the data folder:

```powershell
$env:EXPENSE_LEDGER_HOME = "C:\Users\me\Dropbox\finance"
```

## License

MIT
