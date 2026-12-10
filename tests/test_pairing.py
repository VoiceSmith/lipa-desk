import os
import sys
import tempfile
import unittest
from pathlib import Path

from lipa_speech.pairing import Pairing


class FakeStore:
    """A password store (keyring's three calls)."""

    def __init__(self, broken=False):
        self.kept, self.broken = {}, broken

    def get_password(self, service, account):
        if self.broken:
            raise RuntimeError("locked")
        return self.kept.get((service, account))

    def set_password(self, service, account, value):
        if self.broken:
            raise RuntimeError("locked")
        self.kept[service, account] = value

    def delete_password(self, service, account):
        if (service, account) not in self.kept:
            raise KeyError(account)
        del self.kept[service, account]


class PairingTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.file = Path(self.dir.name) / "lipa-token"

    def test_kept_in_the_password_store_and_never_in_a_file(self):
        store = FakeStore()
        p = Pairing(self.file, store=lambda: store)
        p.keep("ldt_abc")
        self.assertEqual((store.kept, self.file.exists()), ({("lipa desk", self.dir.name): "ldt_abc"}, False))
        self.assertEqual(Pairing(self.file, store=lambda: store).headers(), {"Authorization": "Bearer ldt_abc"})  # Next start
        p.forget()
        self.assertEqual((store.kept, Pairing(self.file, store=lambda: store).token), ({}, ""))

    def test_without_a_password_store_a_file_only_you_can_read(self):
        p = Pairing(self.file, store=lambda: None)
        p.keep("ldt_abc")
        self.assertEqual(Pairing(self.file, store=lambda: None).token, "ldt_abc")
        if sys.platform != "win32":  # Windows: the user folder's own rights keep it
            self.assertEqual(os.stat(self.file).st_mode & 0o777, 0o600)
        p.forget()
        self.assertFalse(self.file.exists())

    def test_a_store_that_fails_falls_back_to_the_file(self):
        p = Pairing(self.file, store=lambda: FakeStore(broken=True))
        p.keep("ldt_abc")
        self.assertEqual(self.file.read_text(), "ldt_abc")
        self.assertEqual(Pairing(self.file, store=lambda: FakeStore(broken=True)).token, "ldt_abc")
        p.forget()
        self.assertEqual(p.headers(), {})

    def test_in_memory_for_tests(self):
        p = Pairing()
        p.keep("ldt_abc")
        self.assertEqual(p.headers(), {"Authorization": "Bearer ldt_abc"})


if __name__ == "__main__":
    unittest.main()
