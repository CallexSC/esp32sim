"""Private local storage. All operations serialized under the server's root lock."""
from datetime import datetime, timedelta
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import struct
import time
import uuid

SIZE = 16 << 20
HZ = 240_000_000  # esp32s3/src/periph.rs CPU_HZ, waveshare_touch349.rs
BOARD = dict(schema=1, board="waveshare-touch-lcd-3.49", revision="1.1",
             flashBytes=SIZE, psramBytes=8 << 20)
RESET = b"PCF85063" + struct.pack("<QQ", HZ, HZ) + bytes.fromhex(
    "000000008000000106010080808080800018")
REPO = Path(__file__).resolve().parents[1]


class Invalid(ValueError):
    pass


def require(ok, message="Damaged device. Stop the server and check Backups."):
    if not ok:
        raise Invalid(message)


def digest(data):
    return sha256(data).hexdigest()


def name_ok(name):
    return (re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9 _-]{0,47}", name)
            and not name.endswith(" ") and not re.fullmatch(
                r"CON|PRN|AUX|NUL|COM\d|LPT\d", name.upper()))


def check(path):
    for p in (*reversed(path.parents), path):
        try:
            s = p.lstat()
        except FileNotFoundError:
            break
        require(not stat.S_ISLNK(s.st_mode) and not getattr(s, "st_file_attributes", 0) & 1024
                and (stat.S_ISDIR(s.st_mode) or stat.S_ISREG(s.st_mode) and s.st_nlink == 1)
                and p.resolve() == p, "Unsafe storage path or link. Use a private local folder.")
    return path


def read(path, size=None):
    n = check(path).stat().st_size
    require(n == size if size else n <= 8192)
    return path.read_bytes()


def sync_dir(folder):
    if os.name != "nt":
        fd = os.open(folder, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def publish(src, dest):
    check(dest)
    if os.name == "nt":
        import ctypes
        if not ctypes.windll.kernel32.MoveFileExW(str(src), str(dest), 1 | 8):
            raise ctypes.WinError()
    else:
        os.replace(src, dest)
        sync_dir(dest.parent)


def write(path, data):
    tmp = check(path).with_name("." + uuid.uuid4().hex)
    with tmp.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    publish(tmp, path)


def encode(obj):
    return json.dumps(obj, sort_keys=True, indent=2).encode()


def manifest(meta):
    return encode(dict(meta, checksum=digest(encode(meta))))


def rtc_after(data, seconds):
    # PCF85063 snapshot and BCD layout from esp-soc/src/devices/pcf85063.rs.
    require(len(data) == 42 and data[:16] == RESET[:16])
    left, = struct.unpack_from("<Q", data, 16)
    r = bytearray(data[24:])
    masks = bytes.fromhex("a7ffffffff7f3f3f071fffffffbfbf87ff1f")
    require(left <= HZ and (left == 0) == bool(r[0] & 32) and r[8] <= 6
            and all(a & ~b == 0 for a, b in zip(r, masks)))
    mode12 = r[0] & 2
    try:
        hour = int(f"{r[6] & (31 if mode12 else 63):x}")
        if mode12:
            require(1 <= hour <= 12)
            hour = hour % 12 + (12 if r[6] & 32 else 0)
        start = datetime(2000 + int(f"{r[10]:x}"), int(f"{r[9]:x}"), int(f"{r[7]:x}"),
                         hour, int(f"{r[5]:x}"), int(f"{r[4] & 127:x}"))
    except ValueError:
        raise Invalid("Invalid RTC calendar. Check Backups.") from None
    if not left or r[4] & 128 or not seconds:
        return data
    end = start + timedelta(seconds=seconds)
    require(end.year < 2100, "RTC exceeds 2099. Check host time.")
    hour = end.hour
    if mode12:
        hour = (hour - 1) % 12 + 1 + (20 if hour >= 12 else 0)
    weekday = (r[8] + (end.date() - start.date()).days) % 7
    r[4:11] = bytes.fromhex(f"{end:%S%M}{hour:02}{end:%d}0{weekday}{end:%m%y}")
    return data[:24] + r


def validate_flash(data):
    require(len(data) == SIZE and data[0] == 233 and 1 <= data[1] <= 16
            and data[12:14] == b"\x09\0" and data[0x8000:0x8002] == b"\xaaP",
            "Choose a 16 MiB assembled S3 image with a partition table at 0x8000.")


class Store:
    def __init__(self, path, clock=time.time):
        root = Path(path).absolute()
        require(".." not in root.parts and not root.drive.startswith("\\\\")
                and not root.is_relative_to(REPO) and not REPO.is_relative_to(root)
                and not any(":" in p or p.endswith((" ", ".")) for p in root.parts[1:]),
                "Choose a separate local storage folder outside the repository.")
        check(root).mkdir(parents=True, exist_ok=True, mode=0o700)
        self.lock = check(root / ".wavy.lock").open("a+b")
        try:
            self.lock.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(self.lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.lock.close()
            raise Invalid("Storage in use. Stop the other launcher first.") from None
        self.devices = root / "VirtualWavy"
        self.firmware = root / "Firmware"
        for folder in (self.devices, self.firmware, root / "Exports"):
            check(folder).mkdir(exist_ok=True)
        self.clock = clock
        self.sessions = {}

    def names(self):
        return [p.name for p in check(self.devices).iterdir() if name_ok(p.name)
                and check(p).is_dir()]

    def reference(self, key, data=None):
        require(re.fullmatch("[0-9a-f]{64}", key))
        folder = check(self.firmware / key)
        meta = encode(dict(sha256=key, size=SIZE))
        if data is not None and not folder.exists():
            staging = self.firmware / ("." + uuid.uuid4().hex)
            staging.mkdir()
            write(staging / "flash.bin", data)
            write(staging / "manifest.json", meta)
            publish(staging, folder)
        require(read(folder / "manifest.json") == meta
                and digest(read(folder / "flash.bin", SIZE)) == key,
                "Reference firmware damaged. Restore it from the original.")

    def create(self, name, data):
        require(name_ok(name), "Use 1-48 letters, digits, spaces, _ or - starting with a letter or digit. Avoid reserved names.")
        require(name.lower() not in [n.lower() for n in self.names()], "Name already used.")
        validate_flash(data)
        key = digest(data)
        self.reference(key, data)
        folder = self.devices / ("." + uuid.uuid4().hex)
        folder.mkdir()
        for sub in ("Persistent", "Backups", "Logs"):
            (folder / sub).mkdir()
        fixture = json.loads((REPO / "tools/wavy-rc1.json").read_bytes())
        meta = dict(BOARD, id=uuid.uuid4().hex, name=name, firmwareId=key, firmwareSha256=key,
                    version=fixture["version"] if key == fixture["flashSha256"] else None,
                    created=int(self.clock()), lastBoot=None)
        self.commit(folder, meta, data, RESET)
        publish(folder, self.devices / name)

    def commit(self, folder, meta, flash, rtc, boot=None):
        # Immutable, content-addressed blobs. device.json is the sole commit point.
        updated = dict(meta, lastBoot=boot, lastSave=int(self.clock()), flash=digest(flash), rtc=digest(rtc))
        if boot is not None:
            require(boot <= updated["lastSave"], "Clock moved backwards. Correct host time and retry.")
        for kind, data in (("flash", flash), ("rtc", rtc)):
            blob = check(folder / "Persistent" / (updated[kind] + "." + kind + ".bin"))
            if not blob.exists():
                write(blob, data)
            else:
                require(read(blob, len(data)) == data)
        current = folder / "device.json"
        backup = folder / "Backups" / "previous.json"
        obsolete = []
        if "flash" in meta:
            require(read(current) == manifest(meta), "State changed on disk. Save blocked.")
            if check(backup).exists():
                previous = json.loads(read(backup))
                require(isinstance(previous, dict))
                require(previous.pop("checksum") == digest(encode(previous)) and previous["id"] == meta["id"])
                for key in ("flash", "rtc"):
                    old = previous[key]
                    require(re.fullmatch("[0-9a-f]{64}", old))
                    if old not in (meta[key], updated[key]):
                        obsolete.append(folder / "Persistent" / (old + "." + key + ".bin"))
            for key, size in (("flash", SIZE), ("rtc", 42)):
                if meta[key] != updated[key]:
                    require(digest(read(folder / "Persistent" / (meta[key] + "." + key + ".bin"), size)) == meta[key])
            write(backup, manifest(meta))
        write(current, manifest(updated))
        # Clean only files referenced by the superseded backup, after commit.
        for path in obsolete:
            try:
                check(path).unlink()
            except (OSError, Invalid):
                pass
        return updated

    def load(self, name):
        require(name in self.names(), "Choose an existing device.")
        folder = self.devices / name
        raw = read(folder / "device.json")
        m = json.loads(raw)
        require(isinstance(m, dict) and m.pop("checksum") == digest(encode(m)))
        require(manifest(m) == raw and m.items() >= BOARD.items()
                and m["name"] == name and m["firmwareId"] == m["firmwareSha256"]
                and re.fullmatch("[a-f0-9]{32}", m["id"])
                and all(type(m[k]) is int and m[k] >= 0 for k in ("created", "lastSave"))
                and (m["lastBoot"] is None or type(m["lastBoot"]) is int)
                and (m["version"] is None or isinstance(m["version"], str)))
        self.reference(m["firmwareId"])
        def blob(k, size):
            require(re.fullmatch("[0-9a-f]{64}", m[k]))
            data = read(folder / "Persistent" / (m[k] + "." + k + ".bin"), size)
            require(digest(data) == m[k])
            return data
        flash = blob("flash", SIZE)
        validate_flash(flash)
        return m, flash, rtc_after(blob("rtc", 42), 0)

    def request(self, op, name="", token="", data=b""):
        if op == "list":
            return "", encode(sorted(self.names()))
        if op == "create":
            self.create(name, data)
            return "", b""
        now = time.monotonic()
        session = self.sessions.get(name)
        if op == "close" and not session:
            return "", b""
        if op == "open":
            require(not session or now - session["seen"] > 120,
                    "Device in use. End the other session or wait two minutes after a crash.")
            meta, flash, rtc = self.load(name)
            boot = int(self.clock())
            elapsed = boot - meta["lastSave"]
            if not (rtc[28] & 128 or rtc[24] & 32):
                require(0 <= elapsed <= 366 * 86400, "Check host clock. RTC gap outside 0-366 days.")
                rtc = rtc_after(rtc, elapsed)
            token = uuid.uuid4().hex
            self.sessions[name] = dict(token=token, seen=now, meta=meta, boot=boot, flash=flash)
            return token, rtc + flash
        require(session and session["token"] == token, "Session expired. Save blocked. Keep this tab open.")
        session["seen"] = now
        if op == "close":
            del self.sessions[name]
        elif op == "save":
            require(len(data) >= 74 and (len(data)-74) % 4098 == 0, "Invalid checkpoint.")
            rtc = rtc_after(data[:42], 0)
            flash = bytearray(session["flash"])
            for i in range(74, len(data), 4098):
                offset = int.from_bytes(data[i:i+2], "little") * 4096
                require(offset < SIZE)
                flash[offset:offset+4096] = data[i+2:i+4098]
            require(sha256(flash).digest() == data[42:74], "Flash delta mismatch. Retry the pending checkpoint.")
            validate_flash(flash)
            folder = self.devices / name
            meta = session["meta"]
            updated = self.commit(folder, meta, flash, rtc, session["boot"])
            session.update(meta=updated, flash=flash)
        else:
            require(op == "heartbeat", "Unknown operation.")
        return "", b""
