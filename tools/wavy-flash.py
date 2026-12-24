"""Build a Waveshare 3.49 virtual flash from a full fresh-v1 package."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import zipfile

FLASH = 16 << 20
TABLE = 0x8000
ENTRY = struct.Struct("<HBBII16sI")
PARTS = {"selector": ("otadata", 1, 0), "app0": ("app0", 0, 16),
         "app1": ("app1", 0, 17), "assets": ("assets", 1, 64)}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError(f"duplicate key: {key}")
        result[key] = value
    return result


def partitions(table, layout):
    bounds = {"bootloader": (0, TABLE), "table": (TABLE, 0xc00)}
    previous = TABLE + 0x1000
    names = set()
    for i, part in enumerate(layout):
        magic, kind, sub, start, size, label, flags = ENTRY.unpack_from(table, i * ENTRY.size)
        name = label.rstrip(b"\0").decode()
        if (magic, kind, sub, start, size, name, flags) != (
                0x50aa, part["type"], part["subtype"], part["offset"], part["size"],
                part["name"], part["flags"]):
            raise ValueError(f"partition mismatch at index {i}")
        if (not name or "\0" in name or name in names or start < previous or not size
                or start + size > FLASH or start % (0x1000 if kind else 0x10000) or size % 0x1000):
            raise ValueError(f"invalid partition: {name}")
        names.add(name)
        previous = start + size
        for role, expected in PARTS.items():
            if name == expected[0]:
                if (name, kind, sub) != expected or flags:
                    raise ValueError(f"wrong partition for {role}")
                bounds[role] = start, size
    end = len(layout) * ENTRY.size
    # ESP partition table checksum record followed by erased padding.
    checksum = b"\xeb\xeb" + b"\xff" * 14 + hashlib.md5(table[:end]).digest()
    if table[end:] != checksum + b"\xff" * (len(table) - end - ENTRY.size):
        raise ValueError("unexpected partition entries or bad table checksum")
    if not PARTS.keys() <= bounds.keys():
        raise ValueError("missing required partition")
    return bounds


def assemble(package):
    if len(set(package.namelist())) != len(package.namelist()):
        raise ValueError("duplicate ZIP member")
    manifest = json.loads(package.read("firmware.json"), object_pairs_hook=unique)
    if (manifest["schemaVersion"] != 1 or manifest["kind"] != "firmware"
            or not any(h["chip"] == "ESP32-S3" and h["flashBytes"] == FLASH
                       and h["model"] == "ESP32-S3-Touch-LCD-3.49" for h in manifest["hardware"])):
        raise ValueError("unsupported package or target")
    [plan] = [p for p in manifest["plans"] if p["storagePolicy"] == "fresh-v1"]
    components = unique((c["role"], c) for c in manifest["components"])
    roles = set(PARTS) | {"bootloader", "table"}
    if (components.keys() != roles or len({c["filename"] for c in components.values()}) != len(roles)
            or plan["mode"] != "full" or sorted(plan["roles"]) != sorted(roles - {"app1"})):
        raise ValueError("unexpected fresh plan or components")

    def read(role, start, capacity):
        c = components[role]
        info = package.getinfo(c["filename"])
        if (type(c["offset"]) is not int or c["offset"] != start or type(c["size"]) is not int
                or not 0 < c["size"] == info.file_size <= capacity):
            raise ValueError(f"invalid offset or size for {role}")
        data = package.read(info)
        sha = digest(data)
        if len(data) != c["size"] or sha != c["sha256"]:
            raise ValueError(f"integrity failure for {role}")
        print(info.filename, hex(start), len(data), sha, role in plan["roles"])
        return data

    table = read("table", TABLE, 0xc00)
    if len(table) != 0xc00 or digest(table) != manifest["tableSha256"]:
        raise ValueError("invalid partition table")
    bounds = partitions(table, manifest["layout"])
    image = bytearray(b"\xff") * FLASH
    for role, (start, capacity) in bounds.items():
        data = table if role == "table" else read(role, start, capacity)
        if role in plan["roles"]:
            image[start:start + len(data)] = data
    print("virtual flash", len(image), digest(image))
    return manifest, image


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--fixture", type=Path)
    args = parser.parse_args()
    with zipfile.ZipFile(args.package) as package:
        manifest, image = assemble(package)
    if args.fixture:
        expected = json.loads(args.fixture.read_bytes())
        if (manifest["packageId"] != expected["packageId"] or manifest["version"] != expected["version"]
                or digest(args.package.read_bytes()) != expected["packageSha256"]
                or digest(image) != expected["flashSha256"]):
            raise ValueError("regression fixture mismatch")
    args.output.write_bytes(image)
