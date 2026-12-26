"""Check the RC1 guest's paired restart evidence against Round 2C."""
import hashlib
import json
from pathlib import Path
import sys


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(fresh, run):
    fixture = json.loads(Path(__file__).with_name("wavy-rc1.json").read_bytes())
    original = fresh.read_bytes()
    require(hashlib.sha256(original).hexdigest() == fixture["flashSha256"], "wrong initial flash")
    for name in ("set", "resume", "flash"):
        data = (run / (name + ".bin")).read_bytes()
        require(len(data) == 16 << 20, name + ": wrong flash size")
        for start, end in [(0, 0x9000), (0xe000, 0xf10000), (0xff0000, len(data))]:
            require(data[start:end] == original[start:end], f"{name}: change outside NVS/ffat at range {start:#x}")
        fs = data[0xf10000:0xff0000]
        nvs = data[0x9000:0xe000]
        require(b"settings.txt" in fs and b"h24=0\n" in fs, name + ": missing 12-hour setting")
        require(b"rtcV2" + bytes(11) + b"2CTU" in nvs, name + ": missing guest RTC witness")
        require((b"done\0" in nvs) == (name != "set"), name + ": unexpected migration state")
        digest = hashlib.sha256(data).hexdigest()
        require(digest == fixture["savedFlash"][name], name + ": unexpected flash " + digest)
        print(name, digest)

    for name, seconds in [("set", 0x02), ("resume", 0x12), ("battery", 0x22), ("only", 0x07)]:
        data = (run / (name + ".rtc")).read_bytes()
        require(len(data) == 42 and data[:8] == b"PCF85063", name + ": bad snapshot")
        require(0 < int.from_bytes(data[16:24], "little") <= int.from_bytes(data[8:16], "little") == 240000000,
                name + ": invalid clock or phase")
        require(data[27:35] == bytes([0x5a, seconds, 1, 0x12, 1, 0, 1, 0x26]),
                name + ": unexpected RTC " + data[27:35].hex())
        print(name, data[27:35].hex())


if __name__ == "__main__":
    verify(Path(sys.argv[1]), Path(sys.argv[2]))
