"""Synthetic packages and captures only. Run with python tools/test-wavy.py."""
import hashlib
import io
import json
from pathlib import Path
import runpy
import tempfile
import unittest
import zipfile

from PIL import Image

flash = runpy.run_path(str(Path(__file__).with_name("wavy-flash.py")))
pixels = runpy.run_path(str(Path(__file__).with_name("wavy-captures.py")))["pixels"]


class WavyTests(unittest.TestCase):
    def setUp(self):
        self.layout = [
            dict(name=name, type=kind, subtype=sub, offset=offset, size=size, flags=0)
            for name, kind, sub, offset, size in [
                ("otadata", 1, 0, 0xb000, 0x2000),
                ("app0", 0, 16, 0x20000, 0x20000),
                ("app1", 0, 17, 0x40000, 0x20000),
                ("assets", 1, 64, 0x60000, 0x1000)]]
        self.data = {r: r.encode() for r in ("bootloader", "selector", "app0", "app1", "assets")}
        self.offsets = dict(bootloader=0, table=0x8000, selector=0xb000,
                            app0=0x20000, app1=0x40000, assets=0x60000)

    def build(self, corrupt=None, duplicate=False):
        entries = b"".join(flash["ENTRY"].pack(0x50aa, p["type"], p["subtype"], p["offset"],
                                               p["size"], p["name"].encode(), 0) for p in self.layout)
        table = entries + b"\xeb\xeb" + b"\xff" * 14 + hashlib.md5(entries).digest()
        self.data["table"] = table.ljust(3072, b"\xff")
        components = [dict(role=r, filename=r, size=len(d), sha256=hashlib.sha256(d).hexdigest(),
                           offset=self.offsets[r]) for r, d in self.data.items()]
        if duplicate:
            components.append(components[0])
        manifest = dict(kind="firmware", schemaVersion=1, packageId="synthetic", version="other",
                        hardware=[dict(chip="ESP32-S3", model="ESP32-S3-Touch-LCD-3.49", flashBytes=1 << 24)],
                        layout=self.layout, components=components, tableSha256=hashlib.sha256(self.data["table"]).hexdigest(),
                        plans=[dict(storagePolicy="fresh-v1", mode="full",
                                    roles=["table", "selector", "app0", "assets", "bootloader"])])
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as archive:
            archive.writestr("firmware.json", json.dumps(manifest))
            for role, data in self.data.items():
                archive.writestr(role, bytes(len(data)) if role == corrupt else data)
        with zipfile.ZipFile(buf) as archive:
            return flash["assemble"](archive)[1]

    def test_relocated(self):
        image = self.build()
        self.assertEqual(len(image), 16 << 20)
        for role, data in self.data.items():
            pos = self.offsets[role]
            self.assertEqual(image[pos:pos + len(data)], b"\xff" * len(data) if role == "app1" else data)

    def test_unused_integrity(self):
        self.assertRaisesRegex(ValueError, "integrity", self.build, "app1")

    def test_duplicate(self):
        self.assertRaisesRegex(ValueError, "duplicate", self.build, duplicate=True)

    def test_wrong_offset(self):
        self.offsets["app0"] += 1
        self.assertRaisesRegex(ValueError, "offset", self.build)

    def test_overflow(self):
        self.data["assets"] = bytes(4097)
        self.assertRaisesRegex(ValueError, "size", self.build)

    def test_overlap(self):
        self.layout[1]["size"] += 0x1000
        self.assertRaisesRegex(ValueError, "invalid partition", self.build)

    def test_past_flash(self):
        self.layout[-1]["size"] = 1 << 24
        self.assertRaisesRegex(ValueError, "invalid partition", self.build)

    def test_captures(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "screen.png"
            self.assertRaises(FileNotFoundError, pixels, path)
            Image.new("RGB", (172, 640)).save(path)
            self.assertRaises(ValueError, pixels, path)
            Image.new("RGB", (640, 172)).save(path)
            pixels(path)
            path.write_bytes(path.read_bytes()[:50])
            self.assertRaises((OSError, SyntaxError), pixels, path)


if __name__ == "__main__":
    unittest.main()
