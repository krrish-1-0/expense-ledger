#!/usr/bin/env python3
"""expense-ledger - a dependency-free personal expense tracker.

Records expenses in ~/.expense-ledger/ledger.json and produces category and
monthly reports with optional per-category budgets.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

HOME = Path(os.environ.get("EXPENSE_LEDGER_HOME", Path.home() / ".expense-ledger"))
DB_FILE = HOME / "ledger.json"
DATE_FMT = "%Y-%m-%d"


def today() -> str:
    return datetime.now().strftime(DATE_FMT)


def load() -> dict[str, Any]:
    if not DB_FILE.exists():
        return {"expenses": [], "budgets": {}}
    try:
        with DB_FILE.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            raise ValueError("ledger root is not an object")
        data.setdefault("expenses", [])
        data.setdefault("budgets", {})
        return data
    except (json.JSONDecodeError, OSError, ValueError) as exc:
        print(f"error: could not read ledger ({exc})", file=sys.stderr)
        raise SystemExit(1) from exc


def save(data: dict[str, Any]) -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    tmp = DB_FILE.with_name(DB_FILE.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
    tmp.replace(DB_FILE)


def fmt_money(value: float) -> str:
    return f"{value:,.2f}"


def cmd_add(args: argparse.Namespace) -> None:
    date = args.date or today()
    try:
        datetime.strptime(date, DATE_FMT)
    except ValueError:
        print(f"error: date must be YYYY-MM-DD, got '{date}'", file=sys.stderr)
        raise SystemExit(1)
    if args.amount <= 0:
        print("error: amount must be positive", file=sys.stderr)
        raise SystemExit(1)
    data = load()
    entry = {
        "id": len(data["expenses"]) + 1,
        "date": date,
        "amount": round(args.amount, 2),
        "category": args.category.strip().lower() or "misc",
        "note": (args.note or "").strip(),
    }
    data["expenses"].append(entry)
    save(data)
    print(f"Added #{entry['id']}: {entry['date']}  {entry['category']}  {fmt_money(entry['amount'])}")


def cmd_list(args: argparse.Namespace) -> None:
    rows = load()["expenses"]
    if args.month:
        rows = [r for r in rows if r["date"].startswith(args.month)]
    if args.category:
        wanted = args.category.lower()
        rows = [r for r in rows if r["category"] == wanted]
    rows = sorted(rows, key=lambda r: (r["date"], r["id"]), reverse=True)[: args.limit]
    if not rows:
        print("No expenses found.")
        return
    print(f"{'ID':>4}  {'DATE':<10}  {'CATEGORY':<16} {'AMOUNT':>12}  NOTE")
    print("-" * 70)
    for r in rows:
        print(
            f"{r['id']:>4}  {r['date']:<10}  {r['category']:<16} "
            f"{fmt_money(r['amount']):>12}  {r.get('note', '')}"
        )
    print(f"\nTotal: {fmt_money(sum(r['amount'] for r in rows))}")


def cmd_report(args: argparse.Namespace) -> None:
    data = load()
    month = args.month or datetime.now().strftime("%Y-%m")
    rows = [r for r in data["expenses"] if r["date"].startswith(month)]
    if not rows:
        print(f"No expenses for {month}.")
        return
    totals: dict[str, float] = defaultdict(float)
    for r in rows:
        totals[r["category"]] += r["amount"]
    budgets = data["budgets"]
    print(f"MONTHLY REPORT - {month}")
    print("=" * 56)
    print(f"{'CATEGORY':<18} {'SPENT':>12} {'BUDGET':>12} {'STATUS':>10}")
    print("-" * 56)
    for category, spent in sorted(totals.items(), key=lambda kv: -kv[1]):
        budget = budgets.get(category)
        if budget:
            status = "OVER" if spent > budget else "ok"
            budget_s = fmt_money(budget)
        else:
            status = "-"
            budget_s = "-"
        print(f"{category:<18} {fmt_money(spent):>12} {budget_s:>12} {status:>10}")
    print("-" * 56)
    total = sum(totals.values())
    total_budget = sum(v for k, v in budgets.items() if k in totals)
    budget_s = fmt_money(total_budget) if total_budget else "-"
    print(f"{'TOTAL':<18} {fmt_money(total):>12} {budget_s:>12}")
    print(f"\n{len(rows)} expense(s) recorded.")


def cmd_budget(args: argparse.Namespace) -> None:
    data = load()
    for raw in args.values:
        if "=" not in raw:
            print(f"error: expected CATEGORY=AMOUNT, got '{raw}'", file=sys.stderr)
            raise SystemExit(1)
        category, amount_s = raw.split("=", 1)
        try:
            amount = float(amount_s)
        except ValueError:
            print(f"error: invalid amount '{amount_s}'", file=sys.stderr)
            raise SystemExit(1)
        category = category.strip().lower()
        if amount <= 0:
            data["budgets"].pop(category, None)
            print(f"Removed budget for '{category}'")
        else:
            data["budgets"][category] = round(amount, 2)
            print(f"Budget for '{category}': {fmt_money(amount)}")
    save(data)


def cmd_categories(args: argparse.Namespace) -> None:
    data = load()
    counts: dict[str, int] = defaultdict(int)
    for row in data["expenses"]:
        counts[row["category"]] += 1
    print("Categories in use:")
    for category, count in sorted(counts.items()):
        budget = data["budgets"].get(category)
        extra = f"  (budget {fmt_money(budget)})" if budget else ""
        print(f"  {category:<18} {count:>4} expense(s){extra}")


def cmd_export(args: argparse.Namespace) -> None:
    rows = load()["expenses"]
    if args.format == "json":
        text = json.dumps(rows, indent=2, ensure_ascii=False)
    else:
        import io

        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=["id", "date", "amount", "category", "note"])
        writer.writeheader()
        writer.writerows(rows)
        text = buf.getvalue()
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"Exported {len(rows)} expense(s) to {args.output}")
    else:
        print(text, end="" if text.endswith("\n") else "\n")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="expense-ledger", description="A dependency-free personal expense tracker."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("add", help="Record an expense")
    p.add_argument("amount", type=float, help="Amount spent (positive)")
    p.add_argument("-c", "--category", default="misc", help="Category (default: misc)")
    p.add_argument("-n", "--note", help="Optional note")
    p.add_argument("-d", "--date", help="Date YYYY-MM-DD (default: today)")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("list", help="List expenses")
    p.add_argument("--month", help="Filter by YYYY-MM")
    p.add_argument("-c", "--category", help="Filter by category")
    p.add_argument("-n", "--limit", type=int, default=50)
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("report", help="Monthly category report")
    p.add_argument("--month", help="Month YYYY-MM (default: current)")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("budget", help="Set or remove category budgets")
    p.add_argument(
        "values",
        nargs="+",
        help="CATEGORY=AMOUNT pairs; AMOUNT 0 removes the budget",
    )
    p.set_defaults(func=cmd_budget)

    p = sub.add_parser("categories", help="List categories in use")
    p.set_defaults(func=cmd_categories)

    p = sub.add_parser("export", help="Export expenses")
    p.add_argument("--format", choices=["csv", "json"], default="csv")
    p.add_argument("-o", "--output", help="Write to file instead of stdout")
    p.set_defaults(func=cmd_export)

    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.command == "list" and args.limit < 1:
        print("error: --limit must be positive", file=sys.stderr)
        raise SystemExit(1)
    args.func(args)


if __name__ == "__main__":
    main()
