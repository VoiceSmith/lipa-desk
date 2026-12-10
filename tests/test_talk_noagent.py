import asyncio
import unittest

from lipa_speech.talk.chat import NoAgent


def reply(text, can=("Tell the time, the date and the day", "Play songs and videos on YouTube", "Weather and news")):
    async def run():
        return "".join([p async for p in NoAgent(lambda: list(can)).reply([{"role": "user", "text": text}])])
    return asyncio.run(run())


class NoAgentTests(unittest.TestCase):
    def test_thanks_hello_and_bye(self):
        for said in ["Okay, cool. Thank you.", "Thanks!", "thank you so much", "Cheers"]:
            self.assertEqual(reply(said), "My pleasure! What else can I do for you?", said)
        self.assertEqual(reply("Hello there"), "Hi! What can I do for you?")
        self.assertEqual(reply("That's all, thanks"), "Bye! Talk soon.")

    def test_anything_else_says_what_it_can_do(self):
        self.assertEqual(reply("What is the meaning of life?"),
                         "Here's what I can do: tell the time, the date and the day; play songs and videos on YouTube; weather and news. "
                         "Connect your lipa page in Settings to ask anything else.")
        self.assertEqual(reply("Who are you?", can=()), "Connect your lipa page in Settings to ask anything else.")


if __name__ == "__main__":
    unittest.main()
