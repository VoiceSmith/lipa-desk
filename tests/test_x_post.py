import asyncio
import unittest
from urllib.parse import parse_qs, urlsplit

from agents.user.x_post import XPost
from agents.user.x_post.tools import written
from lipa_core import Memory


def agent(**settings):
    opened = []
    return XPost(open_url=opened.append, settings=Memory({"x_post": settings})), opened


def text_of(url):
    return parse_qs(urlsplit(url).query).get("text", [""])[0]


class XPostTests(unittest.TestCase):
    def test_the_examples_in_its_skill_md(self):
        for e in XPost.skills.examples:
            if not e.model_only:
                self.assertEqual(XPost.skills.rules(e.said), e.action, e.said)

    def test_your_words_written_up_in_a_new_post(self):
        a, opened = agent()
        said = asyncio.run(a.handle("Write a tweet saying shipping Lipa Desk today"))
        self.assertEqual(said, "Your post is ready on X: check it and press Post.")
        self.assertTrue(opened[0].startswith("https://x.com/intent/post?"))
        self.assertEqual(text_of(opened[0]), "Shipping Lipa Desk today.")

    def test_an_empty_one_and_an_ending(self):
        a, opened = agent(ending="#buildinpublic")
        self.assertIn("Type it there", asyncio.run(a.handle("Write a tweet")))
        self.assertEqual(opened[0], "https://x.com/intent/post")
        asyncio.run(a.handle("Tweet: coffee first!"))
        self.assertEqual(text_of(opened[1]), "Coffee first! #buildinpublic")

    def test_too_long(self):
        a, _ = agent()
        self.assertIn("over 280", asyncio.run(a.handle("Write a tweet saying " + "very " * 60 + "long")))

    def test_written(self):
        self.assertEqual(written("  good   morning "), "Good morning.")
        self.assertEqual(written("is it friday?"), "Is it friday?")
        self.assertEqual(written("new app #ai"), "New app #ai")
        self.assertEqual(written(""), "")

    def test_only_x(self):
        self.assertEqual(XPost.skills.network, ("x.com",))
        with self.assertRaises(PermissionError):
            agent()[0].web.check("https://example.com/")


if __name__ == "__main__":
    unittest.main()
