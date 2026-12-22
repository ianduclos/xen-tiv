"""The OSC settings, kept in a small file in the home folder so that they are the same next time."""

import json
import os
import re
from dataclasses import asdict, dataclass, fields
from pathlib import Path

FILE = Path(os.environ.get("XEN_TIV_SETTINGS", Path.home() / ".config" / "xen-tiv" / "settings.json"))


@dataclass(frozen=True)
class OscSettings:
    on: bool = True
    send_host: str = "127.0.0.1"        # this computer
    send_port: int = 57187
    hear_port: int = 57186
    hear_network: bool = False          # also hear other computers, not only this one
    root: str = "/xentiv"               # what every address begins with

    def __post_init__(self):
        """Raises ValueError with a sentence for the page when something makes no sense."""
        for field in fields(self):
            if type(getattr(self, field.name)) is not field.type:
                raise ValueError(f"{field.name} is not of the right kind")
        if not re.fullmatch(r"[A-Za-z0-9.\-]+", self.send_host):
            raise ValueError("The computer to send to must be a name or a number such as 192.168.1.20.")
        for port in (self.send_port, self.hear_port):
            if not 1024 <= port <= 65535:
                raise ValueError("Ports must be from 1024 to 65535.")
        if not re.fullmatch(r"(/[A-Za-z0-9_\-]+)+", self.root):
            raise ValueError("Addresses must begin with / and a word, such as /xentiv.")
        if self.send_port == self.hear_port and self.send_host in ("127.0.0.1", "localhost"):
            raise ValueError("Sending and hearing need two different ports, or the page would hear itself.")


def load() -> OscSettings:
    """The settings kept, or the usual ones if there are none or the file is damaged."""
    try:
        return OscSettings(**json.loads(FILE.read_text()))
    except (OSError, ValueError, TypeError):
        return OscSettings()


def save(settings: OscSettings) -> None:
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(asdict(settings), indent=2) + "\n")
