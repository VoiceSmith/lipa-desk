import asyncio
import unittest
from datetime import datetime

from agents.system.clock import SKILLS, Clock
from lipa_core import Memory

NOW = datetime(2026, 12, 8, 15, 5)


def answer(said, now=NOW, hours="12"):
    clock = Clock(now=lambda: now, settings=Memory({"clock": {"hours": hours}}))
    return asyncio.run(clock.handle(said))


class ClockTests(unittest.TestCase):
    def test_the_time(self):
        for said in ["What time is it?", "What's the time?", "What is the time now", "Tell me the time please.",
                     "Can you tell me what time it is?", "Lipa, what time is it?", "Time?"]:
            self.assertEqual(answer(said), "It's 3:05 PM.", said)
        self.assertEqual(answer("What time is it?", datetime(2026, 12, 8, 9, 0)), "It's 9 AM.")
        self.assertEqual(answer("What time is it?", datetime(2026, 12, 8, 0, 30)), "It's 12:30 AM.")

    def test_24_hours_when_chosen(self):
        self.assertEqual(answer("What time is it?", hours="24"), "It's 15:05.")
        self.assertEqual(answer("What time is it?", datetime(2026, 12, 8, 9, 0), hours="24"), "It's 9:00.")

    def test_the_date_and_day(self):
        for said in ["What's the date today?", "What is today's date?", "What date is it?", "Today's date."]:
            self.assertEqual(answer(said), "It's Tuesday, December 8, 2026.", said)
        for said in ["What day is it?", "What day is it today?", "Which day is today?", "What's the day today?", "What day of the week is it?"]:
            self.assertEqual(answer(said), "It's Tuesday.", said)

    def test_tomorrow_and_yesterday(self):
        for said in ["What day is tomorrow?", "What day will it be tomorrow?", "Which day is tomorrow", "Lipa, what's the day tomorrow?",
                     "What day is it tomorrow?", "Tomorrow is what day?", "Tomorrow will be which day of the week?"]:
            self.assertEqual(answer(said), "Tomorrow is Wednesday.", said)
        self.assertEqual(answer("What day was yesterday?"), "Yesterday was Monday.")
        self.assertEqual(answer("What's the date tomorrow?"), "Tomorrow is Wednesday, December 9, 2026.")
        self.assertEqual(answer("What was yesterday's date?"), "Yesterday was Monday, December 7, 2026.")
        self.assertEqual(answer("Yesterday was what date?"), "Yesterday was Monday, December 7, 2026.")
        self.assertEqual(answer("Today is which day?"), "It's Tuesday.")
        self.assertEqual(answer("What day is tomorrow?", datetime(2026, 12, 31, 23, 0)), "Tomorrow is Friday.")  # across a year

    def test_questions_for_the_agent_are_left_alone(self):
        for said in ["What time do you open?", "What time do you close on Sunday?", "Is it a good time to book?",
                     "What day are you closed?", "What day is the market?", "What day is your tomorrow special?", "What's the date of the event?", "Play Time by Hans Zimmer"]:
            self.assertIsNone(answer(said), said)

    def test_a_system_agent_that_needs_no_internet(self):
        self.assertEqual((SKILLS.kind, SKILLS.network, SKILLS.model), ("system", (), ("time", "date", "day")))
        for e in SKILLS.examples:  # Its Simple rules match every example in its SKILL.md that isn't the model's
            if not e.model_only:
                self.assertEqual(SKILLS.rules(e.said), e.action, e.said)

    def test_a_model_may_be_asked_its_questions_but_not_others(self):
        self.assertTrue(SKILLS.questions)
        self.assertTrue(SKILLS.worth_asking("Do you know which weekday it will be tomorrow?"))  # A question, yet worth asking
        self.assertTrue(SKILLS.worth_asking("Can you tell me what day it is tomorrow?"))  # Polite, still the clock's
        self.assertFalse(SKILLS.worth_asking("Do you have WiFi?"))  # No cue
        for said in ["What time do you open?", "Are you open tomorrow?", "What day are you closed?", "When do we meet today?",
                     "Is your bar open on that day?"]:
            self.assertFalse(SKILLS.worth_asking(said), said)  # About the business: the lipa agent's, never the model's
        from agents.user.youtube import SKILLS as YOUTUBE
        self.assertFalse(YOUTUBE.worth_asking("Do you play live music?"))  # Most agents: a question is the lipa agent's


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
