import unittest
from datetime import datetime

from lipa_speech.basics import answer

NOW = datetime(2026, 12, 8, 15, 5)


class BasicsTests(unittest.TestCase):
    def test_the_time(self):
        for said in ["What time is it?", "What's the time?", "What is the time now", "Tell me the time please.",
                     "Can you tell me what time it is?", "Lipa, what time is it?", "Time?"]:
            self.assertEqual(answer(said, NOW), "It's 3:05 PM.", said)
        self.assertEqual(answer("What time is it?", datetime(2026, 12, 8, 9, 0)), "It's 9 AM.")
        self.assertEqual(answer("What time is it?", datetime(2026, 12, 8, 0, 30)), "It's 12:30 AM.")

    def test_the_date_and_day(self):
        for said in ["What's the date today?", "What is today's date?", "What date is it?", "Today's date."]:
            self.assertEqual(answer(said, NOW), "It's Tuesday, December 8, 2026.", said)
        for said in ["What day is it?", "What day is it today?", "Which day is today?", "What's the day today?"]:
            self.assertEqual(answer(said, NOW), "It's Tuesday.", said)

    def test_questions_for_the_agent_are_left_alone(self):
        for said in ["What time do you open?", "What time do you close on Sunday?", "Is it a good time to book?",
                     "What day are you closed?", "What's the date of the event?", "Play Time by Hans Zimmer"]:
            self.assertIsNone(answer(said, NOW), said)


class QuestionTests(unittest.TestCase):
    """Questions for the business never go to a model brain, which takes them for commands; they reach the lipa agent."""

    def test_questions_for_the_business_and_requests_for_the_computer(self):
        from lipa_core.words import is_question
        for said in ["Do you play live music?", "Is the music loud in the evening?", "Can I watch the game at your bar?",
                     "I'd like to hear about your specials", "What songs does your band play?", "Hey Lipa, do you have WiFi?"]:
            self.assertTrue(is_question(said), said)
        for said in ["Put some relaxing jazz on", "Can you play some Adele", "Could you find a video on how to fold a shirt",
                     "Any videos on black holes?", "I feel like listening to the Beatles"]:
            self.assertFalse(is_question(said), said)
