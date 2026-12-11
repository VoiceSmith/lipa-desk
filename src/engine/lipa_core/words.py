"""Plain words from what was heard: politeness and the wake word taken off, and which sentences are questions for the
business. For every brain and every agent."""
import re

POLITE = re.compile(r"^(?:(?:hey|hi|ok|okay)\s+lipa\b[,!]?\s*)?(?:(?:ok|okay|alright|all right|now|so|hey)\b[,!]?\s+)?"
                    r"(?:(?:please|can you|could you|would you|will you|would you mind|"
                    r"i want to|i'd like to|i would like to|let's|lets)\s+)*", re.I)


GREETING = ("hey", "hi", "ok", "okay")
WORD = re.compile(r"[^\W\d_]+")
TAIL = ("a", "of", "uh", "ah", "er")  # The end of a name, written by Whisper as a word of its own
VOWELS = {"a": "A", "e": "I", "i": "I", "y": "I", "o": "O", "u": "O"}


def sound(letters: str) -> str:
    """Roughly how it sounds: double letters as one, each run of vowels as one. Whisper writes a name it doesn't know
    in many ways ("Leap a", "Leepa", "Lippa"); they all sound like Lipa ("lIpA")."""
    s = re.sub(r"(.)\1+", r"\1", letters.lower().replace("ph", "f").replace("ck", "k"))
    return re.sub(r"[aeiouy]+", lambda m: VOWELS[m.group()[0]], s)


class Woke:
    """Where the wake word ends in what was heard: text[woke.end():] is the rest."""

    def __init__(self, end: int):
        self._end = end

    def end(self) -> int:
        return self._end


class WakeWord:
    """ "Lipa, ...", "Hey Lipa ...": the wake word at the start of what was heard, by how it sounds, not how Whisper
    spelled it. Another word, set in Settings, works the same."""

    def __init__(self, word: str = "lipa"):
        core = WORD.findall(word.lower())
        while len(core) > 1 and core[0] in GREETING:  # "Hey Nova": "Nova" wakes it too
            core = core[1:]
        self.sound, self.size = sound("".join(core)), len(core)

    def is_name(self, word: str) -> bool:
        """One word that is its name, a greeting run into it included ("Helipa", "Heylipa": "Hey Lipa")."""
        w = word.lower()
        return sound(w) == self.sound or any(w.startswith(g) and sound(w[len(g):]) == self.sound for g in ("hey", "he", "hi", "ok"))

    def only_name(self, text: str) -> bool:
        """ "Lipa. Lipa. Lipa.": its name over and over, and nothing else. Whisper on noise, not someone asking."""
        words = [w for w in WORD.findall(text) if w.lower() not in GREETING]
        return len(words) >= 3 and all(self.is_name(w) for w in words)

    def match(self, text: str) -> "Woke | None":
        words = list(WORD.finditer(text))
        if self.size == 1 and words and self.is_name(words[0].group()):  # "Helipa, what time is it?"
            end = words[0].end()
            return Woke(end + len(re.match(r"[\s,.!:]*", text[end:]).group()))
        start = 1 if len(words) > 1 and words[0].group().lower() in GREETING else 0
        for n in range(min(self.size + 1, len(words) - start), 0, -1):  # "Leap a": two words Whisper made of one
            heard = sound("".join(w.group() for w in words[start:start + n]))
            # Its last vowel may run into the next word ("Lipa off" heard as "Leap off")
            short = n == self.size and self.sound[-1:] in ("A", "I", "O") and heard == self.sound[:-1]
            if heard == self.sound or short:
                last = start + n - 1
                if short and last + 1 < len(words) and words[last + 1].group().lower() in TAIL:
                    last += 1  # "Leap of what time is it?": "of" is the rest of "Lipa"
                end = words[last].end()
                return Woke(end + len(re.match(r"[\s,.!:]*", text[end:]).group()))
        return None


def wake_word(word: str = "lipa") -> WakeWord:
    return WakeWord(word)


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
