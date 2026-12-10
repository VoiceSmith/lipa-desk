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


if __name__ == "__main__":
    unittest.main()
