#!/usr/bin/env python3
"""expense-ledger: a tiny personal expense tracker.

Stores entries in a plain CSV file you can open anywhere. Tracks
spending and income, summarizes by category and month, and can check a
monthly budget. All data stays on your machine.
"""
import argparse
import csv
import sys
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

FIELDS = ["date", "type", "amount", "category", "note"]
VALID_TYPES = ("expense", "income")


class LedgerError(Exception):
    pass


def _read_rows(path):
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames != FIELDS:
            raise LedgerError(
                "%s is not an expense-ledger file (expected header: %s)"
                % (path, ",".join(FIELDS)))
        return list(reader)


def _write_rows(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def add_entry(path, amount, category, note="", entry_type="expense",
              entry_date=None):
    if entry_type not in VALID_TYPES:
        raise LedgerError("type must be one of: %s" % ", ".join(VALID_TYPES))
    try:
        amount = Decimal(str(amount))
    except InvalidOperation:
        raise LedgerError("invalid amount: %r" % amount)
    if amount <= 0:
        raise LedgerError("amount must be positive")
    entry_date = entry_date or date.today().isoformat()
    try:
        date.fromisoformat(entry_date)
    except ValueError:
        raise LedgerError("invalid date %r (expected YYYY-MM-DD)" % entry_date)
    category = category.strip()
    if not category:
        raise LedgerError("category must not be empty")
    rows = _read_rows(path)
    rows.append({
        "date": entry_date,
        "type": entry_type,
        "amount": str(amount),
        "category": category,
        "note": note.strip(),
    })
    _write_rows(path, rows)
    return rows[-1]


def _check_month(month):
    """Validate a YYYY-MM month filter; a loose prefix like 2024-1 would
    otherwise also match 2024-10, 2024-11 and 2024-12."""
    try:
        date.fromisoformat(month + "-01")
    except (ValueError, TypeError):
        raise LedgerError("invalid month %r (expected YYYY-MM)" % month)
    if len(month) != 7:
        raise LedgerError("invalid month %r (expected YYYY-MM)" % month)


def _filter(rows, month=None, entry_type=None):
    if month:
        _check_month(month)
    out = []
    for row in rows:
        if month and not row["date"].startswith(month):
            continue
        if entry_type and row["type"] != entry_type:
            continue
        out.append(row)
    return out


def summarize(rows, month=None):
    """Return (expense_totals_by_category, income_total, expense_total)."""
    by_category = defaultdict(Decimal)
    income_total = Decimal("0")
    for row in _filter(rows, month):
        try:
            amount = Decimal(row["amount"])
        except InvalidOperation:
            raise LedgerError(
                "invalid amount %r in entry dated %s" % (row["amount"], row["date"]))
        if row["type"] == "income":
            income_total += amount
        else:
            by_category[row["category"]] += amount
    expense_total = sum(by_category.values(), Decimal("0"))
    return dict(by_category), income_total, expense_total


def months_present(rows):
    return sorted({row["date"][:7] for row in rows})


def format_summary(by_category, income_total, expense_total, month=None,
                   budget=None, currency=""):
    label = "month %s" % month if month else "all time"
    lines = ["summary (%s)" % label, "-" * 34]
    for category in sorted(by_category, key=lambda c: -by_category[c]):
        lines.append("%-18s %10s %s" % (category, by_category[category], currency))
    lines.append("-" * 34)
    lines.append("%-18s %10s %s" % ("total expenses", expense_total, currency))
    lines.append("%-18s %10s %s" % ("total income", income_total, currency))
    lines.append("%-18s %10s %s" % ("net", income_total - expense_total, currency))
    if budget is not None:
        budget = Decimal(str(budget))
        remaining = budget - expense_total
        state = "under budget" if remaining >= 0 else "OVER BUDGET"
        lines.append("%-18s %10s %s (%s)" % ("budget", budget, currency, state))
        lines.append("%-18s %10s %s" % ("remaining", remaining, currency))
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Personal expense tracker storing plain CSV.")
    parser.add_argument("--file", default="ledger.csv",
                        help="ledger CSV file (default: ./ledger.csv)")
    parser.add_argument("--currency", default="",
                        help="label appended to amounts (e.g. KWD, USD)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_add = sub.add_parser("add", help="add an expense")
    p_add.add_argument("amount")
    p_add.add_argument("category")
    p_add.add_argument("--note", default="")
    p_add.add_argument("--type", choices=VALID_TYPES, default="expense")
    p_add.add_argument("--date", default=None, help="YYYY-MM-DD (default: today)")

    p_list = sub.add_parser("list", help="list entries")
    p_list.add_argument("--month", help="YYYY-MM")
    p_list.add_argument("--type", choices=VALID_TYPES)

    p_sum = sub.add_parser("summary", help="totals by category")
    p_sum.add_argument("--month", help="YYYY-MM")
    p_sum.add_argument("--budget", help="monthly expense budget to check against")

    sub.add_parser("months", help="list months that have entries")
    args = parser.parse_args(argv)
    path = Path(args.file)

    try:
        if args.cmd == "add":
            entry = add_entry(path, args.amount, args.category,
                              note=args.note, entry_type=args.type,
                              entry_date=args.date)
            print("added: %s %s %s (%s)" % (entry["date"], entry["type"],
                                            entry["amount"], entry["category"]))
        elif args.cmd == "list":
            rows = _filter(_read_rows(path), month=args.month, entry_type=args.type)
            if not rows:
                print("no entries")
            for row in rows:
                note = " - %s" % row["note"] if row["note"] else ""
                print("%s  %-7s %10s  %-15s%s" % (
                    row["date"], row["type"], row["amount"], row["category"], note))
        elif args.cmd == "summary":
            by_category, income, expenses = summarize(_read_rows(path), month=args.month)
            print(format_summary(by_category, income, expenses, month=args.month,
                                 budget=args.budget, currency=args.currency))
        elif args.cmd == "months":
            for mth in months_present(_read_rows(path)):
                print(mth)
        return 0
    except LedgerError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
