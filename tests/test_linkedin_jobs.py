import asyncio
import unittest
from urllib.parse import parse_qs, urlsplit

from agents.user.linkedin_jobs import LinkedInJobs
from lipa_core import Memory


def agent(**settings):
    opened = []
    a = LinkedInJobs(open_url=opened.append, settings=Memory({"linkedin_jobs": settings}))
    return a, opened


def query(url):
    return {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}


class LinkedInJobsTests(unittest.TestCase):
    def test_the_examples_in_its_skill_md(self):
        for e in LinkedInJobs.skills.examples:
            if not e.model_only:
                self.assertEqual(LinkedInJobs.skills.rules(e.said), e.action, e.said)

    def test_your_role_and_place_easy_apply_and_recent(self):
        a, opened = agent(role="Python developer", location="Pune")
        said = asyncio.run(a.handle("Apply for a job"))
        self.assertEqual(said, "Opening LinkedIn: Python developer jobs in Pune, Easy Apply, past 24 hours.")
        self.assertTrue(opened[0].startswith("https://www.linkedin.com/jobs/search/?"))
        self.assertEqual(query(opened[0]), {"keywords": "Python developer", "location": "Pune", "f_AL": "true",
                                            "f_TPR": "r86400", "sortBy": "DD"})

    def test_a_role_named_and_your_filters(self):
        a, opened = agent(role="Python developer", posted="week", workplace="remote")
        said = asyncio.run(a.handle("Apply for a data analyst job"))
        self.assertEqual(said, "Opening LinkedIn: remote data analyst jobs, Easy Apply, past week.")
        self.assertEqual(query(opened[0]), {"keywords": "data analyst", "f_AL": "true", "f_TPR": "r604800", "f_WT": "2", "sortBy": "DD"})
        self.assertNotIn("easy_apply", a.SETTINGS)

    def test_no_role_yet(self):
        a, opened = agent()
        self.assertIn("Set your role", asyncio.run(a.handle("Apply for a job")))
        self.assertEqual(query(opened[0]), {"f_AL": "true", "f_TPR": "r86400", "sortBy": "DD"})

    def test_only_linkedin(self):
        self.assertEqual(LinkedInJobs.skills.network, ("www.linkedin.com",))
        with self.assertRaises(PermissionError):
            agent()[0].web.check("https://example.com/")


if __name__ == "__main__":
    unittest.main()
