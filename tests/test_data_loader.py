import unittest
from pathlib import Path

from polling_dashboard.utils.data_loader import (
    compute_leaderboard,
    compute_summary,
    filter_data,
    load_sources,
)


BASE_DIR = Path(__file__).resolve().parents[1]
CONFIG_PATH = BASE_DIR / "polling_dashboard" / "config" / "sources.yaml"


class TestDataLoader(unittest.TestCase):
    def setUp(self):
        self.df = load_sources(CONFIG_PATH)

    def test_load_sources_returns_rows(self):
        self.assertFalse(self.df.empty)
        self.assertIn("source", self.df.columns)
        self.assertIn("PeilerNL", set(self.df["source"]))

    def test_filter_data_by_race(self):
        race = self.df["race"].iloc[0]
        filtered = filter_data(self.df, race=race)
        self.assertTrue((filtered["race"] == race).all())

    def test_compute_summary_has_required_columns(self):
        summary = compute_summary(self.df)
        expected_columns = {
            "race",
            "candidate",
            "support_mean",
            "support_median",
            "last_poll",
            "polls",
            "avg_sample_size",
        }
        self.assertTrue(expected_columns.issubset(summary.columns))

    def test_leaderboard_returns_leader_per_race(self):
        leaderboard = compute_leaderboard(self.df)
        self.assertFalse(leaderboard.empty)
        self.assertIn("leader", leaderboard.columns)
        # Verify leader belongs to existing candidates for each race
        for _, row in leaderboard.iterrows():
            race_candidates = self.df[self.df["race"] == row["race"]]["candidate"].unique()
            self.assertIn(row["leader"], race_candidates)


if __name__ == "__main__":
    unittest.main()
