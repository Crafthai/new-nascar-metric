import sqlite3
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app import app, calculate_custom_metrics

DB_PATH = Path(__file__).parent / "race_logs.db"


class TestRaceLogsDatabaseAndApp(unittest.TestCase):
    def setUp(self):
        self.assertTrue(DB_PATH.exists(), f"Database not found at {DB_PATH}")
        self.conn = sqlite3.connect(DB_PATH)
        self.conn.row_factory = sqlite3.Row

    def tearDown(self):
        self.conn.close()

    def test_01_table_exists_and_has_expected_columns(self):
        cursor = self.conn.execute("PRAGMA table_info(race_logs)")
        columns = []
        for row in cursor.fetchall():
            columns.append(row["name"])

        self.assertGreater(len(columns), 0, "race_logs table has no columns")
        required_cols = [
            "driver_name",
            "driver_url",
            "race_date",
            "race_url",
            "start_pos",
            "finish_pos",
            "rating",
        ]
        for col in required_cols:
            self.assertIn(col, columns, f"Missing expected column: {col}")

    def test_02_database_is_populated(self):
        count_row = self.conn.execute("SELECT COUNT(*) AS cnt FROM race_logs").fetchone()
        self.assertGreater(count_row["cnt"], 0, "race_logs table is empty")

    def test_03_no_duplicate_driver_race_entries(self):
        dupes = self.conn.execute(
            """
            SELECT driver_url, race_url, COUNT(*) AS dup_count
            FROM race_logs
            GROUP BY driver_url, race_url
            HAVING COUNT(*) > 1
            """
        ).fetchall()
        self.assertEqual(len(dupes), 0, f"Found duplicate (driver_url, race_url) rows: {dupes}")

    def test_04_custom_metrics_calculation(self):
        sample_row = {
            "start_pos": 10,
            "finish_pos": 4,
            "avg_pos": 8.0,
            "gfp_plus_minus": 5,
            "pct_t15_laps": 75.0,
            "pct_laps_led": 10.0,
            "fastest_laps": 6,
            "laps": 200,
        }
        enriched = calculate_custom_metrics(sample_row)
        self.assertEqual(enriched["pos_diff"], 6)
        self.assertIsNotNone(enriched["custom_rating"])
        self.assertGreater(enriched["custom_rating"], 0)

    def test_05_api_logs_endpoint_returns_data(self):
        client = TestClient(app)
        response = client.get("/api/logs")
        self.assertEqual(response.status_code, 200)

        payload = response.json()
        self.assertIn("count", payload)
        self.assertIn("logs", payload)
        self.assertGreater(payload["count"], 0)

        first_log = payload["logs"][0]
        self.assertIn("pos_diff", first_log)
        self.assertIn("custom_rating", first_log)


if __name__ == "__main__":
    unittest.main(verbosity=2)