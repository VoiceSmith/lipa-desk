"""One voice call from lipa's widget (the agents on this computer answer first; the rest goes to the lipa agent), in its own socket protocol (public/voice.js):
  in:  16-bit mono PCM at 16 kHz (binary); {"type": "control", "action": "stop"}
  out: {"type": "status", "content": "connected"}, {"type": "transcript", "role", "text"}, {"type": "transcript_end"},
       {"type": "audio", "data": base64 PCM, "rate"}, {"type": "interrupted"}
"""
import asyncio
import base64
import re
import time

from aiohttp import web

from lipa_core.words import wake_word

from ..ports import Chat, Ear, Mouth
from ..voice.turns import Turns, pcm16_to_float

LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
URL = re.compile(r"https?://\S+")
MARKS = re.compile(r"[*_#`~>|]+")
SORRY = "Sorry, I couldn't answer that. Could you say it again?"
# Listening for "Lipa" (Settings › Listen): asleep, every sentence is dropped until one begins with "Lipa"; then awake, as a call
# you tapped, until "Lipa off" or two minutes with nothing for it
OFF = re.compile(r"^(?:off|stop listening|go to sleep|sleep)\W*$", re.I)
AWAKE_FOR = 120  # Seconds awake after the last thing it heard for it
YES, ASLEEP = "Yes?", "Okay. Say {} when you need me."
ENDED = "\x04"  # Your lipa agent ends its reply with this when you have finished: hang up


def spoken(text: str) -> str:
    """Chat text as it should sound: links by their label, no markdown."""
    text = URL.sub("the link in the chat", LINK.sub(r"\1", text))
    return re.sub(r"\s+", " ", MARKS.sub(" ", text)).strip()


def next_piece(text: str, first: bool) -> str:
    """The first piece may end at a comma, to start speaking sooner; after that only at sentence ends, so it sounds whole."""
    for m in re.finditer(r"[,;:.?!]\s" if first else r"[.?!]\s", text):
        if m.start() + 1 >= (20 if first else 30):
            return text[: m.end()]
    return ""


class Call:
    def __init__(self, ws: web.WebSocketResponse, ear: Ear, mouth: Mouth, chat: Chat, greeting: str, voice: str = "female",
                 route=None, wake: str = ""):
        self.ws, self.ear, self.mouth, self.chat = ws, ear, mouth, chat
        self.wake = wake_word(wake) if wake else None  # Listening for its wake word ("Lipa", or yours): no greeting; asleep
        self.word = wake                                 # until it's said, awake until "Lipa off" or AWAKE_FOR
        self.awake_until = 0.0
        self.dozing = None  # Tells the page when it falls asleep again
        self.route = route  # A sentence -> (what an agent said, which), broadcast to the agents (crew.route); None: no agents
        self.greeting, self.voice = greeting, voice
        self.turns = Turns()
        self.history: list[dict] = [{"role": "assistant", "text": greeting}]  # What lipa.live's chat sees: it knows it greeted
        self.answering: "asyncio.Task | None" = None
        self.hearing = asyncio.Lock()  # One utterance at a time, in order
        self.play_until = 0.0  # When the caller's speaker finishes what has been sent

    async def send(self, msg: dict) -> None:
        if not self.ws.closed:
            await self.ws.send_json(msg)

    async def run(self) -> None:
        await self.send({"type": "status", "content": "connected"})
        if not self.wake:
            self.answering = asyncio.create_task(self.say_all([self.greeting]))
        async for msg in self.ws:
            if msg.type == web.WSMsgType.BINARY:
                await self.listen(msg.data)
            elif msg.type == web.WSMsgType.TEXT and '"stop"' in msg.data:
                break
            elif msg.type == web.WSMsgType.TEXT and self.wake and '"wake"' in msg.data:  # A tap: awake, as if its name was said
                await self.sleep(False)
            elif msg.type == web.WSMsgType.TEXT and self.wake and '"sleep"' in msg.data:  # A tap while awake: back to waiting
                await self.sleep(True, quiet=True)
        for task in (self.answering, self.dozing):
            if task:
                task.cancel()

    async def listen(self, pcm: bytes) -> None:
        if self.wake and time.monotonic() < self.play_until + 0.4:  # Its own voice from the speaker: never words for it
            self.turns.reset()
            return
        was = self.turns.talking
        utterance = self.turns.feed(pcm16_to_float(pcm))
        if self.turns.talking and not was and self.awake() and self.answering and not self.answering.done():
            self.answering.cancel()  # They spoke over the answer: stop it
            await self.send({"type": "interrupted"})
        if utterance is not None:
            asyncio.create_task(self.heard(utterance))

    async def heard(self, utterance) -> None:
        async with self.hearing:
            # Waiting for its name, Whisper is told it: on its own it hears "Lipa" as "Leap a", "Le pas" or nothing at all
            text = await asyncio.to_thread(self.ear.hear, utterance, hint=f"Talking to {self.word}.") if self.wake and not self.awake() \
                else await asyncio.to_thread(self.ear.hear, utterance)
        if not text:
            return
        if self.wake and self.wake.only_name(text):
            return  # "Lipa. Lipa. Lipa. ...": Whisper on noise, told to listen for its name. Not someone talking
        woke = self.wake.match(text) if self.wake else None
        if self.wake:
            rest = text[woke.end():].strip() if woke else text
            if not self.awake() and not woke:  # Asleep, and not for lipa desk: dropped here, not shown, logged or sent
                return
            if woke and (not rest or OFF.match(rest)):  # "Lipa": yes?  "Lipa off": asleep again
                await self.sleep(bool(rest))
                return
            await self.stay_awake()
        said = f"Lipa, {text[woke.end():]}" if woke else text  # Agents hear your own wake word as "Lipa" (WAKE)
        done, by = await self.route(said) if self.route else (None, "")  # "": one holding the mic (music playing): ignored
        print(f"heard: {text!r} -> {'ignored, ' + by + ' holds the mic' if done == '' else by or 'the lipa agent'}", flush=True)
        if done == "":  # The song playing, heard by the microphone: not words for anyone
            return
        await self.send({"type": "transcript", "role": "user", "text": text})
        await self.send({"type": "transcript_end"})
        if self.answering and not self.answering.done():
            self.answering.cancel()
        if done:  # An agent's ("open YouTube", "what time is it"): done here, said back, not part of the conversation with the agent
            self.answering = asyncio.create_task(self.say_all([done]))
            return
        self.history.append({"role": "user", "text": text[woke.end():] if woke else text})  # Your lipa agent: without "Lipa,"
        self.answering = asyncio.create_task(self.answer())

    def awake(self) -> bool:
        """Every sentence is for it: a call you tapped, or listening for "Lipa" once it was said."""
        return not self.wake or time.monotonic() < self.awake_until

    async def stay_awake(self) -> None:
        """Awake for AWAKE_FOR more seconds; the page is told when it wakes and when it falls asleep."""
        if not self.awake():
            await self.send({"type": "status", "content": "awake"})
        self.awake_until = time.monotonic() + AWAKE_FOR
        if self.dozing:
            self.dozing.cancel()
        self.dozing = asyncio.create_task(self.doze())

    async def doze(self) -> None:
        await asyncio.sleep(AWAKE_FOR)
        await self.send({"type": "status", "content": "asleep"})

    async def sleep(self, off: bool, quiet: bool = False) -> None:
        """ "Lipa" alone wakes it with a "Yes?"; "Lipa off" puts it back to sleep (quiet: a tap, nothing said)."""
        if self.answering and not self.answering.done():
            self.answering.cancel()
            await self.send({"type": "interrupted"})
        if off:
            self.awake_until = 0.0
            if self.dozing:
                self.dozing.cancel()
            await self.send({"type": "status", "content": "asleep"})
        else:
            await self.stay_awake()
        if not quiet:
            self.answering = asyncio.create_task(self.say_all([ASLEEP.format(self.word) if off else YES]))

    async def answer(self) -> None:
        """Reads the chat's answer and voices it side by side: a sentence is spoken while the next one is still being written."""
        said, parts = [], asyncio.Queue()

        async def speaker():
            while (part := await parts.get()) is not None:
                await self.say(part)
                said.append(part)  # Only what was spoken: cut off, the rest never happened

        voice = asyncio.create_task(speaker())
        buffer, first, finished = "", True, False
        try:
            try:
                async for piece in self.chat.reply(self.history[-20:]):
                    finished = finished or ENDED in piece
                    buffer += piece.replace(ENDED, "")
                    while (part := next_piece(buffer, first)):
                        buffer, first = buffer[len(part):], False
                        parts.put_nowait(part)
                if buffer.strip():
                    parts.put_nowait(buffer)
            except Exception as e:
                print(f"lipa-speech: the chat failed: {e}", flush=True)
                if first and not buffer.strip():
                    parts.put_nowait(SORRY)
            parts.put_nowait(None)
            await voice
            if finished:  # The chat's goodbye has been said: hang up once it has played
                await self.send({"type": "transcript_end"})
                await asyncio.sleep(max(0.0, self.play_until - time.monotonic()))
                await self.send({"type": "control", "action": "end_call"})
        finally:
            voice.cancel()
            if "".join(said).strip():
                self.history.append({"role": "assistant", "text": "".join(said).strip()})
            await self.send({"type": "transcript_end"})

    async def say_all(self, parts: "list[str]") -> None:
        for part in parts:
            await self.say(part)
        await self.send({"type": "transcript_end"})

    async def say(self, text: str) -> float:
        """Speaks it; returns how many seconds it plays."""
        words = spoken(text)
        if not words:
            return 0.0
        pcm, rate = await asyncio.to_thread(self.mouth.speak, words, self.voice)
        await self.send({"type": "transcript", "role": "assistant", "text": f"{words} "})
        await self.send({"type": "audio", "data": base64.b64encode(pcm).decode(), "rate": rate})
        seconds = len(pcm) / 2 / rate
        self.play_until = max(self.play_until, time.monotonic()) + seconds
        return seconds
