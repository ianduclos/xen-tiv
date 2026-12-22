"""The OSC wire format: a message to bytes and back. Integers, floats and text, and bundles when reading."""

import struct

Value = int | float | str


def _padded(data: bytes) -> bytes:
    """Ended with a zero byte and filled up to a multiple of four."""
    return data + b"\0" * (4 - len(data) % 4)


def encode(address: str, *values: Value) -> bytes:
    kinds, data = ",", b""
    for value in values:
        if isinstance(value, str):
            kinds, data = kinds + "s", data + _padded(value.encode())
        elif isinstance(value, int):
            kinds, data = kinds + "i", data + struct.pack(">i", value)
        else:
            kinds, data = kinds + "f", data + struct.pack(">f", value)
    return _padded(address.encode()) + _padded(kinds.encode()) + data


def _text(data: bytes, at: int) -> tuple[str, int]:
    end = data.index(b"\0", at)
    return data[at:end].decode(), end + 4 - end % 4


def decode(data: bytes) -> list[tuple[str, list[Value]]]:
    """The messages in a packet, as (address, values). Raises ValueError if it is not OSC."""
    try:
        if data.startswith(b"#bundle\0"):
            found, at = [], 16                          # the time tag is not used: everything is done at once
            while at < len(data):
                size = struct.unpack_from(">i", data, at)[0]
                if size <= 0:
                    raise ValueError("an empty part in a bundle")
                found += decode(data[at + 4 : at + 4 + size])
                at += 4 + size
            return found
        address, at = _text(data, 0)
        if not address.startswith("/"):
            raise ValueError("no address")
        if at >= len(data):
            return [(address, [])]                      # some programs leave the types out when there are no values
        kinds, at = _text(data, at)
        values: list[Value] = []
        for kind in kinds[1:]:
            if kind == "s":
                value, at = _text(data, at)
            elif kind in "if":
                value = struct.unpack_from(">" + kind, data, at)[0]
                at += 4
            elif kind in "TF":
                value = int(kind == "T")
            else:
                raise ValueError(f"values of type {kind!r} are not read")
            values.append(value)
        return [(address, values)]
    except (struct.error, IndexError, UnicodeDecodeError) as problem:
        raise ValueError(f"not an OSC message: {problem}") from None
