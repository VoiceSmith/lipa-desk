import tempfile
import unittest
from pathlib import Path
from unittest import mock

from lipa_speech import models


class KeptTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())

    def test_a_model_already_here_is_used_not_downloaded(self):
        (self.folder / "qwen").mkdir()
        (self.folder / "qwen" / ".complete").write_text("")  # Made before markers named their source
        with mock.patch("huggingface_hub.snapshot_download") as download:
            self.assertEqual(models.fetch("qwen", self.folder), self.folder / "qwen")
        download.assert_not_called()
        self.assertEqual((self.folder / "qwen" / ".complete").read_text(), models.manifest()["qwen"]["huggingface"])

    def test_a_new_source_replaces_the_old_copy_in_the_same_place(self):
        (self.folder / "qwen").mkdir()
        (self.folder / "qwen" / "old.safetensors").write_text("old")
        (self.folder / "qwen" / ".complete").write_text("someone/old-model")
        with mock.patch("huggingface_hub.snapshot_download") as download:
            models.fetch("qwen", self.folder)
        download.assert_called_once()
        self.assertFalse((self.folder / "qwen" / "old.safetensors").exists())

    def test_your_own_model_reuses_the_dropdowns_copy(self):
        self.assertEqual(models.known("mlx-community/gemma-3-270m-it-8bit"), "gemma")
        self.assertEqual(models.known("ggml-org/gemma-3-270m-it-GGUF", gguf=True), "gemma")
        self.assertIsNone(models.known("someone/another-model"))


if __name__ == "__main__":
    unittest.main()
