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
