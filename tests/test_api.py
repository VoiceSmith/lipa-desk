import io
import unittest
import wave

import numpy as np
from aiohttp.test_utils import TestClient, TestServer

from lipa_speech import api
from lipa_speech.server import make_app
from lipa_speech.settings import Settings
from test_speech import FakeEar, FakeMouth


def wav(seconds=0.5, rate=48000, channels=2) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((np.zeros(int(seconds * rate) * channels)).astype("<i2").tobytes())
    return out.getvalue()


class FunctionTests(unittest.TestCase):
    def test_any_16_bit_wav_becomes_what_whisper_hears(self):
        x = api.wav_to_samples(wav(0.5, 48000, 2))
        self.assertEqual((x.dtype, len(x)), (np.float32, 8000))  # 16 kHz mono
        with self.assertRaises(ValueError):
            api.wav_to_samples(b"not audio")

    def test_hear_and_speak_as_function_calls(self):
        self.assertEqual(api.hear(wav(), ear=FakeEar()), "is the paneer tikka spicy")
        out = api.speak("Hello", mouth=FakeMouth())
        with wave.open(io.BytesIO(out)) as w:
            self.assertEqual((w.getframerate(), w.getnchannels(), w.getnframes()), (24000, 1, 10))


class HttpTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = TestClient(TestServer(make_app(FakeEar(), FakeMouth(), Settings())))
        await self.client.start_server()

    async def asyncTearDown(self):
        await self.client.close()

    async def test_hear_and_speak_over_http(self):
        r = await self.client.post("/lipa-speech/hear", data=wav())
        self.assertEqual(await r.json(), {"text": "is the paneer tikka spicy"})
        r = await self.client.post("/lipa-speech/speak", json={"text": "Hello"})
        self.assertEqual((r.status, r.content_type), (200, "audio/wav"))
        self.assertEqual((await r.read())[:4], b"RIFF")

    async def test_other_websites_cannot_use_them_and_bad_input_is_explained(self):
        r = await self.client.post("/lipa-speech/speak", json={"text": "Hi"}, headers={"Origin": "https://evil.example"})
        self.assertEqual(r.status, 403)
        r = await self.client.post("/lipa-speech/hear", data=b"nope")
        self.assertEqual((r.status, "WAV" in (await r.json())["error"]), (400, True))
        r = await self.client.post("/lipa-speech/speak", json={"text": " "})
        self.assertEqual(r.status, 400)
