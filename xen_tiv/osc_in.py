"""Hearing OSC, and passing it on to the page.

The page does the playing, so each message is handed to it, and it does what
the matching control does. With several pages open, the one opened last acts.
"""

import queue
import socket
import threading

from xen_tiv.osc import decode
from xen_tiv.osc_settings import OscSettings
from xen_tiv.osc_spec import read


class PageLine:
    """The line to the page: messages go in here, and the page's open request takes them out."""

    def __init__(self) -> None:
        self._newest: queue.Queue | None = None

    def connect(self) -> queue.Queue:
        self._newest = queue.Queue(maxsize=1000)
        return self._newest

    def disconnect(self, line: queue.Queue) -> None:
        if self._newest is line:
            self._newest = None

    def pass_on(self, message: dict) -> bool:
        """False when no page is open, or it no longer takes anything."""
        line = self._newest
        try:
            if line is None:
                return False
            line.put_nowait(message)
            return True
        except queue.Full:
            return False


class OscIn:
    def __init__(self, page: PageLine, address: tuple[str, int], root: str = OscSettings.root):
        self.page, self.root = page, root
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self._socket.bind(address)
        except OSError:
            self._socket.close()
            raise
        self._socket.settimeout(0.2)                # so that closing is noticed
        self.address = self._socket.getsockname()
        self._open = True
        self._thread = threading.Thread(target=self._listen, daemon=True)
        self._thread.start()

    def _listen(self) -> None:
        while self._open:
            try:
                data, _ = self._socket.recvfrom(65535)
            except TimeoutError:
                continue
            except OSError:
                return
            try:
                for address, values in decode(data):
                    message = read(address, values, self.root)
                    if message:
                        name, checked = message
                        self.page.pass_on({"name": name, "values": checked, "text": _as_text(address, values)})
            except ValueError as problem:
                # Said on the page, where whoever is patching will look, and in the terminal.
                self.page.pass_on({"problem": str(problem)})
                print(f"OSC not understood: {problem}", flush=True)

    def close(self) -> None:
        self._open = False
        self._thread.join()
        self._socket.close()


def _as_text(address: str, values: list) -> str:
    return " ".join([address] + [f"{value:g}" if isinstance(value, float) else str(value) for value in values])
