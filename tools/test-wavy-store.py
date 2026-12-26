import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import wavy_store as db


class Storage(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = db.Store(self.root, lambda: 100)
        self.addCleanup(self.store.lock.close)
        self.request = self.store.request
        flash = bytearray(db.SIZE)
        flash[:2] = b"\xe9\x01"
        flash[12] = 9
        flash[32768:32770] = b"\xaaP"
        self.flash = bytes(flash)
        self.store.create("Test", self.flash)

    def test_namespace(self):
        for bad in ("..", "CON", "lpt3", "a.", "a ", "one/two", "a:b", "test", "abc~1", "nul.txt"):
            with self.assertRaises(db.Invalid):
                self.store.create(bad, self.flash)
        with self.assertRaises(db.Invalid):
            db.Store(db.REPO / "target")
        with self.assertRaises(db.Invalid):
            db.Store(self.root)
        self.store.create("Other", self.flash)
        self.assertNotEqual(self.store.load("Other")[0]["id"], self.store.load("Test")[0]["id"])
        self.assertEqual(len(list(self.store.firmware.iterdir())), 1)

    def test_alias_and_corruption(self):
        path = self.store.devices / "Test" / "device.json"
        alias = self.root / "alias"
        alias.hardlink_to(path)
        with self.assertRaises(db.Invalid):
            self.store.load("Test")
        alias.unlink()
        path.write_bytes(path.read_bytes().replace(b'"schema": 1', b'"schema": 2'))
        with self.assertRaises(db.Invalid):
            self.store.load("Test")

    def test_lease(self):
        token, _ = self.request("open", "Test")
        with self.assertRaises(db.Invalid):
            self.request("open", "Test")
        self.store.sessions["Test"]["seen"] -= 121
        other, _ = self.request("open", "Test")
        with self.assertRaises(db.Invalid):
            self.request("close", "Test", token)
        self.request("close", "Test", other)

    def test_interruption(self):
        token, _ = self.request("open", "Test")
        current = self.store.devices / "Test" / "device.json"
        original = current.read_bytes()
        new = bytearray(self.flash)
        new[-1] = 1
        data = db.RESET + hashlib.sha256(new).digest() + b"\xff\x0f" + new[-4096:]
        publish = db.publish

        def interrupt(src, dest):
            if dest == current:
                raise OSError(28, "disk full")
            publish(src, dest)

        with patch.object(db, "publish", interrupt), self.assertRaises(OSError):
            self.request("save", "Test", token, data)
        self.assertEqual(self.store.load("Test")[1], self.flash)
        self.request("save", "Test", token, data)
        self.assertEqual(self.store.load("Test")[1], new)
        self.assertEqual((current.parent / "Backups/previous.json").read_bytes(), original)
        with self.assertRaises(db.Invalid):
            self.request("save", "Test", token, data[:-1])

    def test_closed_interval(self):
        token, _ = self.request("open", "Test")
        rtc = bytearray(db.RESET)
        rtc[28] = 0
        self.request("save", "Test", token, rtc + hashlib.sha256(self.flash).digest())
        self.request("close", "Test", token)
        for now in (99, 367 * 86400):
            self.store.clock = lambda: now
            with self.assertRaises(db.Invalid):
                self.request("open", "Test")
        self.store.clock = lambda: 165
        _, data = self.request("open", "Test")
        self.assertEqual(data[28:31].hex(), "050100")

    def test_corrupt_blob(self):
        meta, _, _ = self.store.load("Test")
        folder = self.store.devices / "Test" / "Persistent"
        path = folder / (meta["rtc"] + ".rtc.bin")
        path.write_bytes(bytes(42))
        with self.assertRaises(db.Invalid):
            self.request("open", "Test")

    def test_clock(self):
        self.assertEqual(db.rtc_after(db.RESET, 80), db.RESET)
        data = bytearray(db.RESET)
        data[28:35] = bytes.fromhex("59592328030224")
        self.assertEqual(db.rtc_after(data, 2)[28:35].hex(), "01000029040224")
        data[24] = 2
        data[30] = 0x31
        self.assertEqual(db.rtc_after(data, 2)[30], 0x12)
        data[24] |= 32
        data[16:24] = bytes(8)
        self.assertEqual(db.rtc_after(data, 2), data)
        for bad in (data[:-1], data + b"x", bytes(42)):
            with self.assertRaises(db.Invalid):
                db.rtc_after(bad, 1)


if __name__ == "__main__":
    unittest.main()
