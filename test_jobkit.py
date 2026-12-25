import csv, pathlib, tempfile, unittest
import jobkit


class Tests(unittest.TestCase):
    def test_links(self):
        self.assertEqual(jobkit.parse_url("https://jobs.lever.co/a/b"), ("lever", "a", "b"))
        for bad in ("http://jobs.lever.co/a/b", "https://other.invalid/a/b", "https://jobs.lever.co/../b"):
            with self.assertRaises(ValueError):
                jobkit.parse_url(bad)

    def test_flags_and_confirmed_answers(self):
        self.assertEqual(len(jobkit.flags(jobkit.DEMO[1])), 2)
        self.assertIsNone(jobkit.known_answer("Do you need sponsorship?", {"first_name": "Sam"}))

    def test_search_links_are_accepted(self):
        data = {"jobs": [{"id": 7, "title": "T", "location": {"name": "L"}, "absolute_url": "https://careers.example.com/7"}]}
        url = jobkit.rows_from("greenhouse", "acme", data)[0][2]
        self.assertEqual(jobkit.parse_url(url), ("greenhouse", "acme", "7"))

    def test_record(self):
        with tempfile.TemporaryDirectory() as d:
            jobkit.HOME = pathlib.Path(d)
            jobkit.record("u", "prepared"); jobkit.record("u", "submitted")
            rows = list(csv.reader((jobkit.HOME / "applications.csv").open()))
            self.assertEqual([r[2] for r in rows], ["status", "prepared", "submitted"])


if __name__ == "__main__":
    unittest.main()
