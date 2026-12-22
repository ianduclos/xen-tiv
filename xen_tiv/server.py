"""The local page and its JSON interface, on this computer only.

Every request but one is a plain GET and, OSC aside, the server remembers
nothing between them, so any address below can be opened in a browser or
fetched by a script.

/                       the page
/api/setup              the step count, the tone, the span of the sliders
/api/chords             the chord shapes inside a consonance range
/api/fitted_range       the consonance range for another chord size or mode
/api/current            the last chord of a path: pitches, deviations, mode
/api/next               the chords that can follow a chord, nearest first
/api/comparison         the derived 12-tone weights beside the published ones
/api/progression        a generated progression
/api/replace            a progression with one of its chords changed
/api/osc                the OSC settings and the list of messages; a POST changes the settings
/api/osc/chord, off, key  what the page plays, to be sent as OSC
/api/events             OSC messages heard, as they come (server-sent events)
/api/progression.wav    the same as sound, .json as a file to keep and import

The parameters are read in `xen_tiv/api.py`.
"""

import json
import queue
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from xen_tiv import api
from xen_tiv.osc_in import PageLine
from xen_tiv.osc_link import OscLink
from xen_tiv.osc_settings import OscSettings, save
from xen_tiv.osc_spec import as_data
from xen_tiv.tables import SIZES, table

PAGE_DIR = Path(__file__).resolve().parent / "page"
PAGE_TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript", ".mp3": "audio/mpeg",
              ".txt": "text/plain; charset=utf-8"}
PAGE_FOLDERS = (PAGE_DIR, PAGE_DIR / "piano")
QUIET_S = 15.0          # an empty line this often shows whether the page is still there


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args) -> None:
        """No line in the terminal for every request."""

    def _send(self, status: int, body: bytes, kind: str, filename: str | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: int, data: dict) -> None:
        self._send(status, json.dumps(data).encode(), "application/json")

    def do_GET(self) -> None:
        url = urlparse(self.path)
        query = {name: values[-1] for name, values in parse_qs(url.query).items()}
        try:
            if url.path in api.ANSWERS:
                self._send_json(200, api.ANSWERS[url.path](query))
            elif url.path in api.FILES:
                write, kind = api.FILES[url.path]
                body, name = write(query)
                self._send(200, body, kind, name)
            elif url.path.startswith("/api/osc/"):
                if self.server.osc and self.server.osc.out:
                    api.send_osc(self.server.osc.out, url.path.removeprefix("/api/osc/"), query)
                self._send_json(200, {})
            elif url.path == "/api/osc":
                self._send_json(200, self._osc_state())
            elif url.path == "/api/events":
                self._send_events()
            else:
                self._send_page_file(url.path)
        except api.BadRequest as problem:
            self._send_json(400, {"error": str(problem)})

    def do_POST(self) -> None:
        """New OSC settings. Asking for JSON keeps other web sites from sending this: browsers do not let them."""
        if self.path != "/api/osc" or self.headers.get_content_type() != "application/json" or not self.server.osc:
            self._send_json(404, {"error": "not found"})
            return
        try:
            wanted = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 10_000)))
            settings = OscSettings(**wanted)
        except (ValueError, TypeError) as problem:
            self._send_json(400, {"error": str(problem)})
            return
        self.server.osc.apply(settings)
        save(settings)
        self._send_json(200, self._osc_state())

    def _osc_state(self) -> dict:
        osc = self.server.osc
        return {"settings": vars(osc.settings) if osc else None, "problem": osc.problem if osc else "", **as_data()}

    def _send_events(self) -> None:
        """Stays open, and writes each OSC message for the page as it comes."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        line = self.server.page_line.connect()
        try:
            while True:
                try:
                    text = f"data: {json.dumps(line.get(timeout=QUIET_S))}\n\n"
                except queue.Empty:
                    text = ":\n\n"
                self.wfile.write(text.encode())
                self.wfile.flush()
        except OSError:
            pass                    # the page was closed
        finally:
            self.server.page_line.disconnect(line)

    def _send_page_file(self, path: str) -> None:
        file = PAGE_DIR / ("index.html" if path == "/" else path.removeprefix("/"))
        if file.resolve().parent not in PAGE_FOLDERS or not file.is_file():
            self._send_json(404, {"error": "not found"})
            return
        self._send(200, file.read_bytes(), PAGE_TYPES.get(file.suffix, "application/octet-stream"))


class PageServer(ThreadingHTTPServer):
    def __init__(self, port: int, settings: OscSettings | None):
        super().__init__(("127.0.0.1", port), Handler)
        self.page_line = PageLine()
        self.osc = OscLink(self.page_line, settings) if settings else None


def make_server(port: int, settings: OscSettings | None = None) -> PageServer:
    """`settings` None: no OSC at all."""
    return PageServer(port, settings)


def serve(port: int, settings: OscSettings) -> None:
    for size in SIZES:
        table(size)             # worked out now, so that the page never waits for them
    server = make_server(port, settings)
    print(f"xen-tiv: http://127.0.0.1:{server.server_address[1]}/  (Ctrl-C stops it)", flush=True)
    if settings.on:
        print(f"OSC: sends to {settings.send_host}:{settings.send_port}, hears on port {settings.hear_port}", flush=True)
    if server.osc.problem:
        print(f"OSC: {server.osc.problem}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.osc.close()
