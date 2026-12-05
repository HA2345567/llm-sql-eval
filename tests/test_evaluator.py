import unittest

import pandas as pd

from evaluator import compare_dataframes


class CompareDataFramesTests(unittest.TestCase):
    def test_accepts_matching_results_with_same_number_of_columns(self):
        gold = pd.DataFrame({"team": ["Chennai Super Kings"], "wins": [32]})
        generated = pd.DataFrame({"result": ["Chennai Super Kings"], "count": [32]})

        self.assertTrue(compare_dataframes(gold, generated))

    def test_accepts_name_only_answer(self):
        gold = pd.DataFrame({"team": ["Chennai Super Kings"], "wins": [32]})
        generated = pd.DataFrame({"team": ["Chennai Super Kings"]})

        self.assertTrue(compare_dataframes(gold, generated))

    def test_rejects_value_only_answer_when_name_is_expected(self):
        gold = pd.DataFrame({"team": ["Chennai Super Kings"], "wins": [32]})
        generated = pd.DataFrame({"wins": [32]})

        self.assertFalse(compare_dataframes(gold, generated))

    def test_respects_order_sensitive_results(self):
        gold = pd.DataFrame({"season": ["2021", "2022"], "matches": [60, 74]})
        generated = gold.iloc[::-1].reset_index(drop=True)

        self.assertFalse(compare_dataframes(gold, generated, order_sensitive=True))
        self.assertTrue(compare_dataframes(gold, generated, order_sensitive=False))


if __name__ == "__main__":
    unittest.main()
