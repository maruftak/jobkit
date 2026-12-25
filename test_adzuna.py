import unittest
import adzuna


class Adzuna(unittest.TestCase):
    def test_row_and_duplicate_key(self):
        row = adzuna.as_row({"title": "<strong>IT</strong> Support", "company": {"display_name": "A Ltd"}, "created": "2026-12-01T00:00:00Z"})
        self.assertEqual((row["title"], row["posted"]), ("IT Support", "2026-12-01"))
        self.assertEqual(adzuna.same("IT Support", "A Ltd"), adzuna.same("it  support", "A LTD"))


if __name__ == "__main__":
    unittest.main()
