"""Compile the shared app artwork into a multi-resolution Windows ICO resource."""

import struct
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage


def build_icon():
    source = QImage(str(Path(__file__).resolve().parents[1] / "assets/GiamSatTaiXe.png"))
    if source.isNull() or source.width() != source.height():
        raise ValueError("Expected square app artwork")
    sizes = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)
    directory = bytearray(struct.pack("<HHH", 0, 1, len(sizes)))
    offset = 6 + 16 * len(sizes)
    payload = bytearray()
    for size in sizes:
        image = source.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        image = image.convertToFormat(QImage.Format_ARGB32)
        buffer = QBuffer()
        buffer.open(QIODevice.WriteOnly)
        if not image.save(buffer, "PNG"):
            raise RuntimeError("Cannot encode icon")
        data = bytes(buffer.data())
        side = size % 256
        directory.extend(struct.pack("<BBBBHHII", side, side, 0, 0, 1, 32, len(data), offset))
        payload.extend(data)
        offset += len(data)
    Path(__file__).with_name("app.ico").write_bytes(directory + payload)


if __name__ == "__main__":
    build_icon()
