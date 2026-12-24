"""Assemble an erased virtual flash from the local RC1 fresh-v1 package."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import zipfile


def digest(data):
    return hashlib.sha256(data).hexdigest()


with zipfile.ZipFile(sys.argv[1]) as package:
    manifest = json.loads(package.read("firmware.json"))
    if manifest["packageId"] != "Christmas-2026-RC1":
        raise ValueError("expected Christmas-2026-RC1")
    image = bytearray(b"\xff") * (16 << 20)
    offsets = dict(bootloader=0, table=0x8000, selector=0xe000,
                   app0=0x10000, app1=0x490000, assets=0x910000)
    roles = next(p["roles"] for p in manifest["plans"] if p["storagePolicy"] == "fresh-v1")
    if set(roles) != set(offsets) - {"app1"}:
        raise ValueError("unexpected fresh plan")
    for component in manifest["components"]:
        name, role = component["filename"], component["role"]
        data = package.read(name)
        start = offsets.pop(role)
        if (start, len(data), digest(data)) != (component["offset"], component["size"], component["sha256"]):
            raise ValueError(name)
        print(name, hex(start), len(data), digest(data), role in roles)
        if role in roles:
            image[start:start + len(data)] = data
    if offsets or len(image) != 16 << 20:
        raise ValueError("incomplete image")
    for i, part in enumerate(manifest["layout"]):
        magic, kind, sub, start, size, label, flags = struct.unpack_from("<HBBII16sI", image, 0x8000 + 32*i)
        if (magic, kind, sub, start, size, label.rstrip(b"\0").decode(), flags) != (
                0x50aa, part["type"], part["subtype"], part["offset"], part["size"], part["name"], part["flags"]):
            raise ValueError(part["name"])
    if digest(image) != "1034d3effb4076e515014450b1b9f2ddec1596ecaeb842d9be4449a8adabc7e1":
        raise ValueError("unexpected RC1 fresh flash digest")
    print("virtual flash", len(image), digest(image))
    Path(sys.argv[2]).write_bytes(image)
