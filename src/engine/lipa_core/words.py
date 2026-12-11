"""Plain words from what was heard: politeness and the wake word taken off, and which sentences are questions for the
business. For every brain and every agent."""
import re

POLITE = re.compile(r"^(?:(?:hey|hi|ok|okay)\s+lipa\b[,!]?\s*)?(?:(?:ok|okay|alright|all right|now|so|hey)\b[,!]?\s+)?"
                    r"(?:(?:please|can you|could you|would you|will you|would you mind|"
                    r"i want to|i'd like to|i would like to|let's|lets)\s+)*", re.I)


def wake_word(word: str = "lipa") -> "re.Pattern":
    """ "Lipa, ...", "Hey Lipa ...": the wake word at the start of what was heard. Another word, set in Settings, works the same."""
    name = r"\s+".join(map(re.escape, word.split()))
    return re.compile(rf"^\W*(?:hey\s+|ok\s+|okay\s+)?{name}\b[\s,.!:]*", re.I)


WAKE = wake_word()  # "Lipa, what time do you open?" while music plays (agents check it; the call swaps your own word for it)


def clean(text: str) -> str:
    t = POLITE.sub("", text.strip().lower()).strip(" .!?,")
    return re.sub(r"\s+(?:please|for me|right now|now)$", "", t)  # "right now" whole: not "...the time right"



# A question for the business, not a command: "Do you play live music?", "Is the music loud?", "Can I watch the game at your bar?".
# Never asked of a model brain, which takes them for commands; they go to the lipa agent. "Can you play ..." is still a request.
QUESTION = re.compile(r"^(?:do|does|did|is|are|was|were|am|what|what's|which|when|where|who|whose|why|how|can i|could i|may i|"
                      r"should i|shall i|have you|has|will there)\b|\b(?:your|yours|you guys)\b")


def is_question(text: str) -> bool:
    return bool(QUESTION.search(clean(text).replace("’", "'")))


# Who a question is about: "What time do you open?" is about the business (you, we); "Do you know what day it is?" isn't,
# once the polite start is taken off. An agent that answers questions is never asked about one for the business.
ASKING = re.compile(r"^(?:do|can|could|would|will)\s+you\s+(?:please\s+)?(?:know|tell\s+me|check|say|remind\s+me)\b")
BUSINESS = re.compile(r"\b(?:you|your|yours|we|our|ours|us|y'all)\b")


def for_business(text: str) -> bool:
    return bool(BUSINESS.search(ASKING.sub("", clean(text).replace("’", "'"))))
