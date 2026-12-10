import unittest

from lipa_speech.settings import Settings


class OwnModelTests(unittest.TestCase):
    def test_an_id_or_a_link(self):
        for given in ["mlx-community/Qwen2.5-1.5B-Instruct-4bit", "https://huggingface.co/mlx-community/Qwen2.5-1.5B-Instruct-4bit",
                      "huggingface.co/mlx-community/Qwen2.5-1.5B-Instruct-4bit/tree/main", " mlx-community/Qwen2.5-1.5B-Instruct-4bit/ "]:
            s = Settings()
            s.update({"own_model": given, "brain": "own"})
            self.assertEqual((s.own_model, s.brain), ("mlx-community/Qwen2.5-1.5B-Instruct-4bit", "own"), given)

    def test_not_a_model_and_none_yet(self):
        for bad in ["just words", "https://example.com/x", "a/b c", "../../etc"]:
            with self.assertRaises(ValueError, msg=bad):
                Settings().update({"own_model": bad})
        with self.assertRaises(ValueError):
            Settings().update({"brain": "own"})

    def test_choosing_another_brain_forgets_it(self):
        s = Settings()
        s.update({"own_model": "mlx-community/gemma-3-270m-it-8bit", "brain": "own"})
        s.update({"brain": "gemma"})
        self.assertEqual((s.brain, s.own_model), ("gemma", ""))
        s.update({"voice": "male"})  # Other settings leave the brain alone
        self.assertEqual(s.brain, "gemma")


class SmallModelTests(unittest.TestCase):
    def test_gemma_is_a_brain_beside_qwen(self):
        from lipa_speech.models import manifest
        s = Settings()
        s.update({"brain": "gemma"})
        self.assertEqual(s.brain, "gemma")
        self.assertEqual(manifest()["gemma"]["huggingface"], "mlx-community/gemma-3-270m-it-8bit")


class RunnerTests(unittest.TestCase):
    def test_mlx_by_default_or_gguf(self):
        s = Settings()
        self.assertEqual(s.runner, "mlx")
        s.update({"runner": "gguf"})
        self.assertEqual(s.runner, "gguf")
        with self.assertRaises(ValueError):
            s.update({"runner": "cuda"})

    def test_the_runner_used_is_one_this_computer_has(self):
        from unittest import mock
        from lipa_speech import brain
        with mock.patch.object(brain.qwen, "runners", return_value=["gguf"]):
            self.assertEqual(brain.runner_of("mlx"), "gguf")  # Windows and Linux: GGUF whatever was saved
        with mock.patch.object(brain.qwen, "runners", return_value=["mlx", "gguf"]):
            self.assertEqual((brain.runner_of("mlx"), brain.runner_of("gguf")), ("mlx", "gguf"))
        with mock.patch.object(brain.qwen, "runners", return_value=[]):
            self.assertIsNone(brain.runner_of("mlx"))

    def test_each_small_model_has_a_gguf_file(self):
        from lipa_speech.models import described, manifest
        for key in ("qwen", "gemma"):
            g = manifest()[key]["gguf"]
            self.assertTrue(g["file"].endswith(".gguf") and g["huggingface"] and g["size_mb"])
            self.assertEqual(described(key, None, "gguf")["size_mb"], g["size_mb"])


class StartsOffTests(unittest.TestCase):
    def test_an_agent_that_starts_off_is_switched_off_once(self):
        s = Settings()
        self.assertTrue(s.meet([("youtube", "on"), ("weather", "off")]))
        self.assertEqual((s.off, s.seen), (["weather"], ["weather", "youtube"]))
        s.update({"off": []})  # You switch it on: it stays on
        self.assertFalse(s.meet([("youtube", "on"), ("weather", "off")]))
        self.assertEqual(s.off, [])

    def test_weather_starts_off(self):
        from agents.user.weather import Weather
        from agents.user.youtube.tools import YouTube
        self.assertEqual((Weather.skills.starts, YouTube.skills.starts), ("off", "on"))
        from agents.user.x_post import XPost
        self.assertEqual(XPost.skills.starts, "off")


if __name__ == "__main__":
    unittest.main()


class FitTests(unittest.TestCase):
    def test_fit(self):
        from lipa_speech.brain.qwen import fit
        self.assertEqual(fit(' "Hello   world." ', 200), "Hello world.")
        self.assertEqual(fit("One two three. Four five six seven eight nine.", 24), "One two three.")
        self.assertEqual(fit("aaaa bbbb cccc dddd eeee ffff", 12), "aaaa bbbb")
