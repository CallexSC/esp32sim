"""Verify current simulator PNGs, including CRCs and decoded pixels."""
from pathlib import Path
import sys

from PIL import Image


def pixels(path):
    with Image.open(path, formats=["PNG"]) as image:
        if image.size != (640, 172):
            raise ValueError(f"wrong dimensions: {path} {image.size}")
        image.verify()
    with Image.open(path) as image:
        image.load()
        print(path, image.format, *image.size)
        return image.convert("RGB").tobytes()


if __name__ == "__main__":
    root = Path(sys.argv[1])
    frames = {name: pixels(root / f"{name}.png") for name in ("early", "startup", "plain", "swipe")}
    if frames["plain"] == frames["swipe"]:
        raise ValueError("no visible response to the swipe")
