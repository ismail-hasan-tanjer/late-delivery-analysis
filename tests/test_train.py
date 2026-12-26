import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from train import CATEGORICAL, NUMERIC, caught, state_rate, training_rows


class TrainTest(unittest.TestCase):
    def test_training_rows_wait_until_the_promise_is_over(self):
        df = pd.DataFrame({"purchased_at": pd.to_datetime(["2018-01-01 23:00", "2018-01-01 01:00"]),
                           "promised_days": [30, 31]})
        # promised for 31 Jan: judged on 1 Feb. Promised for 1 Feb: judged on 2 Feb.
        self.assertEqual(list(training_rows(df, pd.Timestamp("2018-02-01")).index), [0])

    def test_caught_counts_only_the_flagged_share(self):
        y = [1, 0, 0, 0, 0, 0, 0, 0, 0, 1]
        self.assertEqual(caught(y, [9, 8, 7, 6, 5, 4, 3, 2, 1, 0], share=0.1), (0.5, 1.0))

    def test_unseen_state_gets_the_overall_rate(self):
        train = pd.DataFrame({"customer_state": ["SP", "SP", "RJ", "RJ"], "is_late": [0, 0, 1, 0]})
        rates = state_rate(train, pd.DataFrame({"customer_state": ["RJ", "AC"]}))
        self.assertEqual(list(rates), [0.5, 0.25])

    def test_no_input_is_known_only_after_purchase(self):
        after = {"is_late", "known_at", "days_late", "delivered_at", "shipped_at", "score"}
        self.assertFalse(after & set(CATEGORICAL + NUMERIC))


if __name__ == "__main__":
    unittest.main()