import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from decimal import Decimal
from pathlib import Path

import expense_ledger as m


class LedgerTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "ledger.csv"


class TestAdd(LedgerTestCase):
    def test_add_creates_file_and_row(self):
        entry = m.add_entry(self.path, "12.50", "food", note="lunch",
                            entry_date="2026-12-01")
        self.assertEqual(entry["amount"], "12.50")
        self.assertEqual(entry["category"], "food")
        rows = m._read_rows(self.path)
        self.assertEqual(len(rows), 1)

    def test_rejects_bad_amount(self):
        with self.assertRaises(m.LedgerError):
            m.add_entry(self.path, "abc", "food")
        with self.assertRaises(m.LedgerError):
            m.add_entry(self.path, "-5", "food")

    def test_rejects_bad_date_and_category(self):
        with self.assertRaises(m.LedgerError):
            m.add_entry(self.path, "5", "food", entry_date="13/01/2026")
        with self.assertRaises(m.LedgerError):
            m.add_entry(self.path, "5", "   ")

    def test_rejects_wrong_type(self):
        with self.assertRaises(m.LedgerError):
            m.add_entry(self.path, "5", "food", entry_type="gift")


class TestSummary(LedgerTestCase):
    def _seed(self):
        m.add_entry(self.path, "10", "food", entry_date="2026-11-05")
        m.add_entry(self.path, "15.5", "food", entry_date="2026-12-01")
        m.add_entry(self.path, "20", "transport", entry_date="2026-12-03")
        m.add_entry(self.path, "100", "salary", entry_type="income",
                    entry_date="2026-12-01")

    def test_summary_by_month(self):
        self._seed()
        rows = m._read_rows(self.path)
        by_cat, income, expenses = m.summarize(rows, month="2026-12")
        self.assertEqual(by_cat["food"], Decimal("15.5"))
        self.assertEqual(by_cat["transport"], Decimal("20"))
        self.assertEqual(income, Decimal("100"))
        self.assertEqual(expenses, Decimal("35.5"))

    def test_summary_all_time(self):
        self._seed()
        rows = m._read_rows(self.path)
        by_cat, income, expenses = m.summarize(rows)
        self.assertEqual(by_cat["food"], Decimal("25.5"))
        self.assertEqual(expenses, Decimal("45.5"))

    def test_months_present(self):
        self._seed()
        self.assertEqual(m.months_present(m._read_rows(self.path)),
                         ["2026-11", "2026-12"])

    def test_format_summary_budget_states(self):
        over = m.format_summary({"food": Decimal("60")}, Decimal("0"),
                                Decimal("60"), budget="50", currency="KWD")
        self.assertIn("OVER BUDGET", over)
        under = m.format_summary({"food": Decimal("40")}, Decimal("0"),
                                 Decimal("40"), budget="50")
        self.assertIn("under budget", under)
        self.assertIn("remaining", under)


class TestReadWriteSafety(LedgerTestCase):
    def test_missing_file_reads_empty(self):
        self.assertEqual(m._read_rows(self.path), [])

    def test_foreign_csv_rejected(self):
        self.path.write_text("a,b,c\n1,2,3\n", encoding="utf-8")
        with self.assertRaises(m.LedgerError):
            m._read_rows(self.path)


class TestCli(LedgerTestCase):
    def test_add_then_summary(self):
        base = ["--file", str(self.path), "--currency", "KWD"]
        with redirect_stdout(io.StringIO()):
            rc = m.main(base + ["add", "7.5", "food", "--date", "2026-12-10"])
        self.assertEqual(rc, 0)
        buf = io.StringIO()
        with redirect_stdout(buf):
            m.main(base + ["summary", "--month", "2026-12", "--budget", "10"])
        out = buf.getvalue()
        self.assertIn("food", out)
        self.assertIn("7.5", out)
        self.assertIn("under budget", out)

    def test_list_and_months(self):
        base = ["--file", str(self.path)]
        with redirect_stdout(io.StringIO()):
            m.main(base + ["add", "3", "cafe", "--date", "2026-10-02"])
        buf = io.StringIO()
        with redirect_stdout(buf):
            m.main(base + ["list", "--month", "2026-10"])
        self.assertIn("cafe", buf.getvalue())
        buf = io.StringIO()
        with redirect_stdout(buf):
            m.main(base + ["months"])
        self.assertIn("2026-10", buf.getvalue())

    def test_error_exit_code(self):
        rc = m.main(["--file", str(self.path), "add", "nope", "food"])
        self.assertEqual(rc, 2)




class TestMonthFilter(LedgerTestCase):
    def test_rejects_loose_month_prefix(self):
        with self.assertRaises(m.LedgerError):
            m._filter([], month="2024-1")

    def test_rejects_bad_month(self):
        with self.assertRaises(m.LedgerError):
            m._filter([], month="2024-13")

    def test_valid_month_matches_only_that_month(self):
        rows = [
            {"date": "2024-10-05", "type": "expense", "amount": "3",
             "category": "a", "note": ""},
            {"date": "2024-01-05", "type": "expense", "amount": "9",
             "category": "b", "note": ""},
        ]
        self.assertEqual([r["date"] for r in m._filter(rows, month="2024-01")],
                         ["2024-01-05"])


class TestMalformedRows(LedgerTestCase):
    def test_summarize_reports_bad_amount_as_ledger_error(self):
        self.path.write_text(
            "date,type,amount,category,note\n2024-01-01,expense,abc,x,\n",
            encoding="utf-8")
        with self.assertRaises(m.LedgerError):
            m.summarize(m._read_rows(self.path))

if __name__ == "__main__":
    unittest.main()
