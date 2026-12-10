import asyncio
import unittest
from urllib.parse import parse_qs, urlsplit

from agents.user.x_post import XPost
from agents.user.x_post.tools import tidy, written
from lipa_core import Memory


def agent(write=None, **settings):
    opened = []
    kw = {"write": write} if write else {}
    return XPost(open_url=opened.append, settings=Memory({"x_post": settings}), **kw), opened


def brain(answer):
    asked = []

    async def write(prompt, longest=200):
        asked.append((prompt, longest))
        return answer
    return write, asked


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

    def test_a_short_story_from_the_brain(self):
        write, asked = brain("Shipped lipa desk today after weeks of late nights; the first voice command worked and I cheered")
        a, opened = agent(write=write, ending="#buildinpublic")
        said = asyncio.run(a.handle("Write a tweet saying shipping Lipa Desk today"))
        self.assertEqual(said, "I wrote a short story for your post on X: check it and press Post.")
        self.assertIn("Shipping Lipa Desk today.", asked[0][0])
        self.assertEqual(text_of(opened[0]), "Shipped lipa desk today after weeks of late nights; the first voice command "
                                             "worked and I cheered. #buildinpublic")

    def test_as_said_or_no_model_writes_your_words(self):
        write, asked = brain("A story")
        a, opened = agent(write=write, writes="said")
        asyncio.run(a.handle("Tweet: coffee first"))
        self.assertEqual((asked, text_of(opened[0])), ([], "Coffee first."))
        a, opened = agent(write=brain("")[0])  # Simple rules: the brain writes nothing
        self.assertEqual(asyncio.run(a.handle("Tweet: coffee first")), "Your post is ready on X: check it and press Post.")
        self.assertEqual(text_of(opened[0]), "Coffee first.")

    def test_nothing_said_asks_no_story(self):
        write, asked = brain("A story")
        a, opened = agent(write=write)
        asyncio.run(a.handle("Write a tweet"))
        self.assertEqual((asked, opened[0]), ([], "https://x.com/intent/post"))

    def test_too_long(self):
        a, _ = agent()
        self.assertIn("over 280", asyncio.run(a.handle("Write a tweet saying " + "very " * 60 + "long")))

    def test_tidy(self):
        self.assertEqual(tidy("I'm so excited to ship #LipaDesk today! 🌟 It works. #DIY #CreativeLife"),
                         "I'm so excited to ship LipaDesk today! It works.")
        self.assertEqual(tidy("Good morning 🌐"), "Good morning.")
        self.assertEqual(tidy("Up early. #GoodMorning #MorningGlow 🌟"), "Up early.")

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
