"""
Unit tests for Ask-the-Data chat intent routing (nl_to_sql in app.py)
against outputs/zippto.duckdb.

Run: python test_chat_intents.py
"""

import re
import unittest
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "outputs" / "zippto.duckdb"


def load_nl_to_sql():
    src = (ROOT / "app.py").read_text(encoding="utf-8")
    m = re.search(r"    def nl_to_sql\(q: str\):.*?(?=\n    if user_q:)", src, re.S)
    assert m is not None, "Could not locate nl_to_sql in app.py"
    fn_code = "\n".join(line[4:] for line in m.group(0).splitlines())
    ns = {}
    exec(fn_code, ns)
    return ns["nl_to_sql"]


class TestChatIntents(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nl_to_sql = staticmethod(load_nl_to_sql())
        cls.con = duckdb.connect(str(DB_PATH), read_only=True)

    @classmethod
    def tearDownClass(cls):
        cls.con.close()

    def test_refund_intent(self):
        sql = self.nl_to_sql("What is the refund rate for night vs day orders?")
        self.assertIsNotNone(sql)
        df = self.con.execute(sql).fetchdf()
        self.assertEqual(len(df), 2)
        night_row = df[df["band"] == "Night"].iloc[0]
        self.assertAlmostEqual(float(night_row["refund_rate_pct"]), 2.72, places=2)

    def test_aov_intent(self):
        sql = self.nl_to_sql("What is the average order value (AOV) at night vs day?")
        self.assertIsNotNone(sql)
        df = self.con.execute(sql).fetchdf()
        self.assertEqual(len(df), 2)
        night_row = df[df["band"] == "Night"].iloc[0]
        self.assertAlmostEqual(float(night_row["avg_order_value_inr"]), 475.08, places=2)

    def test_repeat_intent(self):
        sql = self.nl_to_sql("What is the night repeat rate for returning customers?")
        self.assertIsNotNone(sql)
        df = self.con.execute(sql).fetchdf()
        self.assertEqual(len(df), 1)
        self.assertAlmostEqual(float(df.iloc[0]["night_repeat_rate_pct"]), 85.72, places=2)

    def test_cancellation_not_misrouted_to_refunds(self):
        sql = self.nl_to_sql("How many orders were cancelled?")
        self.assertIsNotNone(sql)
        self.assertIn("CANCELLED", sql)
        self.assertNotIn("refund_gmv", sql)
        df = self.con.execute(sql).fetchdf()
        canc_row = df[df["status"] == "CANCELLED"].iloc[0]
        self.assertEqual(int(canc_row["orders"]), 8661)

    def test_existing_intents(self):
        for q in [
            "What is the night contribution margin by city?",
            "Which promo codes are used most at night vs day?",
            "How many orders were placed in each hour of the day?",
            "What is the weekly trend of night orders by city?",
            "What is the on-time % by city at night?",
        ]:
            sql = self.nl_to_sql(q)
            self.assertIsNotNone(sql, f"Expected SQL for: {q}")
            df = self.con.execute(sql).fetchdf()
            self.assertGreater(len(df), 0)

    def test_unsupported_intent_returns_none(self):
        for q in ["Tell me a joke", "Who won the cricket match?", "What is the weather?"]:
            self.assertIsNone(self.nl_to_sql(q))


if __name__ == "__main__":
    unittest.main(verbosity=2)
