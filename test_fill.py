import unittest
import jobkit

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

FORM = """<form onsubmit="document.title='SENT';return false">
<label>Full name ✱ <input id="n"></label><label>LinkedIn URL <input id="l"></label>
<label>Email <input id="e" value="kept"></label><label>Company name <input id="c"></label>
<label>Autofill <input type="file" id="auto"></label><label>Resume <input type="file" id="_systemfield_resume"></label>
<button>Submit</button></form>"""


class Forms(unittest.TestCase):
    def test_form_address(self):
        self.assertIn("embed/job_app?for=a&token=1", jobkit.form_url("https://boards.greenhouse.io/a/jobs/1"))
        self.assertEqual(jobkit.form_url("https://jobs.lever.co/a/b/apply"), "https://jobs.lever.co/a/b/apply")

    @unittest.skipUnless(sync_playwright, "Playwright is not installed")
    def test_fill_never_submits(self):
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome")
            page = browser.new_page()
            page.set_content(FORM)
            jobkit.fill_page(page, {"name": "Sam Lee", "linkedin": "L", "email": "new", "cv": __file__})
            self.assertEqual([page.input_value(i) for i in ("#n", "#l", "#e", "#c", "#auto")], ["Sam Lee", "L", "kept", "", ""])
            self.assertTrue(page.input_value("#_systemfield_resume").endswith("test_fill.py"))
            self.assertNotEqual(page.title(), "SENT")
            browser.close()


if __name__ == "__main__":
    unittest.main()
