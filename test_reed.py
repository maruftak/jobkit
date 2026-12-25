import unittest
import reed


class Reed(unittest.TestCase):
    def test_keeps_entry_level_it_only(self):
        for title in ("1st Line Support", "Junior SOC Analyst", "Graduate Software Engineer"):
            self.assertTrue(reed.keep({"jobTitle": title}), title)
        for title in ("Senior Network Engineer", "Security Officer", "Trainee IT Support", "IT Sales Executive", "Chef", "Psychology Graduate Mental Health Support Assistant"):
            self.assertFalse(reed.keep({"jobTitle": title}), title)

    def test_drops_training_sellers(self):
        self.assertFalse(reed.keep({"jobTitle": "Junior AI Developer", "employerName": "ITOL Recruit"}))


if __name__ == "__main__":
    unittest.main()
