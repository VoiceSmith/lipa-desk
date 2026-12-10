"""Plain words from what was heard: politeness and the wake word taken off, and which sentences are questions for the
business. For every brain and every agent."""
import re

POLITE = re.compile(r"^(?:(?:hey|hi|ok|okay)\s+lipa\b[,!]?\s*)?(?:(?:ok|okay|alright|all right|now|so|hey)\b[,!]?\s+)?"
                    r"(?:(?:please|can you|could you|would you|will you|would you mind|"
                    r"i want to|i'd like to|i would like to|let's|lets)\s+)*", re.I)
WAKE = re.compile(r"^\W*(?:hey\s+|ok\s+|okay\s+)?lipa\b[\s,.!:]*", re.I)  # "Lipa, what time do you open?" while music plays


def clean(text: str) -> str:
    t = POLITE.sub("", text.strip().lower()).strip(" .!?,")
    return re.sub(r"\s+(?:please|for me|right now|now)$", "", t)  # "right now" whole: not "...the time right"



# A question for the business, not a command: "Do you play live music?", "Is the music loud?", "Can I watch the game at your bar?".
# Never asked of a model brain, which takes them for commands; they go to the lipa agent. "Can you play ..." is still a request.
QUESTION = re.compile(r"^(?:do|does|did|is|are|was|were|am|what|what's|which|when|where|who|whose|why|how|can i|could i|may i|"
                      r"should i|shall i|have you|has|will there)\b|\b(?:your|yours|you guys)\b")


def is_question(text: str) -> bool:
    return bool(QUESTION.search(clean(text).replace("’", "'")))
