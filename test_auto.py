import json, pathlib, unittest
import auto

CFG = json.loads((pathlib.Path(__file__).parent / "auto.example.json").read_text())


def q(label, kind="input_text", required=True, options=()):
    return {"label": label, "required": required, "fields": [{"name": label, "type": kind, "values": [{"label": o} for o in options]}]}


class Auto(unittest.TestCase):
    def test_unknown_required_question_blocks(self):
        answers, unanswered = auto.decide([q("Are you related to an official?"), q("Gender", required=False),
                                           q("Do you require sponsorship?", "multi_value_single_select", options=["No", "Yes"])], {}, CFG)
        self.assertEqual(unanswered, ["Are you related to an official?"])
        self.assertEqual(list(answers.values()), [("multi_value_single_select", "Yes")])

    def test_privacy_consent_is_not_assumed(self):
        self.assertTrue(auto.decide([q("Candidate Privacy Notice", "multi_value_multi_select", options=["I agree"])], {}, CFG)[1])

    def test_filters(self):
        self.assertTrue(auto.wanted(("Junior SOC Analyst", "London", "u"), CFG))
        self.assertFalse(auto.wanted(("Senior IT Support", "London", "u"), CFG))
        self.assertTrue(auto.blocked("We cannot sponsor visas", CFG))
        self.assertTrue(auto.blocked("5+ years required", CFG))
        self.assertIsNone(auto.blocked("Graduates welcome", CFG))


if __name__ == "__main__":
    unittest.main()
