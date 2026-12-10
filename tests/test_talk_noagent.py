import asyncio
import unittest

from lipa_speech.talk.chat import NoAgent


def reply(text):
    async def run():
        return "".join([p async for p in NoAgent().reply([{"role": "user", "text": text}])])
    return asyncio.run(run())


class NoAgentTests(unittest.TestCase):
    def test_thanks_hello_and_bye(self):
        for said in ["Okay, cool. Thank you.", "Thanks!", "thank you so much", "Cheers"]:
            self.assertEqual(reply(said), "My pleasure! What else can I do for you?", said)
        self.assertEqual(reply("Hello there"), "Hi! What can I do for you?")
        self.assertEqual(reply("That's all, thanks"), "Bye! Talk soon.")

    def test_anything_else_is_not_sure(self):
        for said in ["Nothing. Oh my God.", "What is the meaning of life?"]:
            self.assertEqual(reply(said), "Sorry, I'm not sure what that is. What can I do for you?", said)


if __name__ == "__main__":
    unittest.main()
