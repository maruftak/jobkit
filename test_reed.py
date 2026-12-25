import unittest
import reed


class Reed(unittest.TestCase):
    def test_keeps_entry_level_it_only(self):
        for title in ("1st Line Support", "Junior SOC Analyst", "Graduate Software Engineer"):
            self.assertTrue(reed.keep({"jobTitle": title}), title)
        for title in ("Senior Network Engineer", "Security Officer", "Trainee IT Support", "IT Sales Executive", "Chef"):
            self.assertFalse(reed.keep({"jobTitle": title}), title)


if __name__ == "__main__":
    unittest.main()
