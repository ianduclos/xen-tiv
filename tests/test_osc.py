"""OSC: the wire format, the list of addresses, and messages through real sockets."""

import json
import socket
import threading
import time
import urllib.error
import urllib.request

import pytest

from xen_tiv.osc import decode, encode
from xen_tiv.osc_in import OscIn, PageLine
from xen_tiv.osc_out import OscOut
from xen_tiv import osc_settings
from xen_tiv.osc_settings import OscSettings
from xen_tiv.osc_spec import HEARD, SENT, listing, read
from xen_tiv.server import make_server


def test_the_wire_format():
    assert encode("/a", 1, "hi") == b"/a\0\0,is\0\0\0\0\1hi\0\0"
    assert decode(encode("/xentiv/chord", "C", "4:5:6", 0.5)) == [("/xentiv/chord", ["C", "4:5:6", 0.5])]
    one, two = encode("/one", 1), encode("/two")
    bundle = b"#bundle\0" + bytes(8) + len(one).to_bytes(4, "big") + one + len(two).to_bytes(4, "big") + two
    assert decode(bundle) == [("/one", [1]), ("/two", [])]
    for bad in (b"", b"hello", b"/a\0\0,i\0\0"):
        with pytest.raises(ValueError):
            decode(bad)


def test_messages_are_checked():
    assert read("/xentiv/next", []) == read("/xentiv/next", [1]) == ("next", [])
    assert read("/xentiv/next", [0]) is None                                # a button let go
    assert read("/xentiv/size", [9.0]) == ("size", [5])                     # brought into range
    assert read("/xentiv/mode", ["pelog"]) == ("mode", ["Pelog"])
    assert read("/xentiv/mode", ["harmonic-minor", 5]) == ("mode", ["Harmonic minor, Hijaz", 5])
    assert read("/xentiv/mode", ["any"]) == ("mode", ["Any"])
    for address, values in (("/xentiv/nothing", []), ("/other/next", []), ("/xentiv/size", []),
                            ("/xentiv/size", ["x"]), ("/xentiv/tuning", ["odd"])):
        with pytest.raises(ValueError):
            read(address, values)
    assert all(f"/xentiv/{message.name}" in listing(OscSettings()) for message in SENT + HEARD)


@pytest.fixture
def heard():
    """A receiver, and a function that gives what it has got so far as (name, values)."""
    receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    receiver.bind(("127.0.0.1", 0))
    receiver.settimeout(0.15)

    def messages():
        got = []
        while True:
            try:
                got += [(a.removeprefix("/xentiv/"), v) for a, v in decode(receiver.recvfrom(65535)[0])]
            except TimeoutError:
                return got

    yield receiver.getsockname(), messages
    receiver.close()


def _play(out, number, voices, wait=0.0, bass=None):
    out.chord(number, wait, "C", "4:5:6", 0.6, [260.0], voices, bass)


def test_chords_are_sent_voice_by_voice(heard):
    target, messages = heard
    out = OscOut(target)
    _play(out, 1, [200.0, 250.0, 300.0], bass=50.0)
    got = messages()
    assert [name for name, _ in got] == ["chord", "mode", "voice", "voice", "voice", "voice"]
    assert got[-1][1] == [0, 50.0, 1]                        # the bass is voice 0
    assert got[2][1] == [1, 200.0, 1]
    _play(out, 2, [200.0, 300.0])                           # one voice fewer, and no bass: both are ended
    assert messages()[2:] == [("voice", [1, 200.0, 1]), ("voice", [2, 300.0, 1]), ("voice", [3, 300.0, 0]),
                              ("voice", [0, 50.0, 0])]
    out.off(3)
    assert messages() == [("off", [])]


def test_an_off_that_is_overtaken_does_not_silence_the_newer_chord(heard):
    target, messages = heard
    out = OscOut(target)
    _play(out, 2, [200.0])
    out.off(1)
    assert "off" not in [name for name, _ in messages()]


def test_a_chord_called_off_while_waiting_is_never_sent(heard):
    target, messages = heard
    out = OscOut(target)
    _play(out, 1, [200.0], wait=0.1)
    out.off(2)
    time.sleep(0.1)
    assert messages() == [("off", [])]


def test_a_message_reaches_the_page():
    server = make_server(0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    ears = OscIn(server.page_line, ("127.0.0.1", 0))
    with urllib.request.urlopen(f"http://127.0.0.1:{server.server_address[1]}/api/events", timeout=5) as events:
        while server.page_line._newest is None:
            time.sleep(0.01)
        socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(encode("/xentiv/size", 4), ears.address)
        assert json.loads(events.readline().removeprefix(b"data: ")) \
            == {"name": "size", "values": [4], "text": "/xentiv/size 4"}
    ears.close()
    server.shutdown()
    server.server_close()


def test_nobody_listening_is_no_problem():
    assert not PageLine().pass_on({"name": "next"})


def test_every_example_is_understood():
    for message in HEARD:
        values = [part if not part.replace(".", "").isdigit() else float(part) for part in message.example.split()]
        assert read(f"/xentiv/{message.name}", values)[0] == message.name


def test_settings_that_make_no_sense_are_refused():
    for wrong in ({"send_port": 80}, {"root": "xentiv"}, {"root": "/a b"}, {"send_host": "a b"}, {"on": 1},
                  {"send_port": 57186}):
        with pytest.raises(ValueError):
            OscSettings(**wrong)


def _free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def test_settings_change_while_running(heard, tmp_path, monkeypatch):
    monkeypatch.setattr(osc_settings, "FILE", tmp_path / "kept" / "settings.json")
    target, messages = heard
    first, second = _free_port(), _free_port()
    server = make_server(0, OscSettings(send_port=target[1], hear_port=first))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = f"http://127.0.0.1:{server.server_address[1]}/api/osc"

    def change(**settings):
        body = json.dumps({**vars(server.osc.settings), **settings}).encode()
        request = urllib.request.Request(address, body, {"Content-Type": "application/json"})
        return json.load(urllib.request.urlopen(request))

    assert change(root="/other", hear_port=second)["settings"]["root"] == "/other"
    assert osc_settings.load() == server.osc.settings                       # kept for next time
    messages()                                                              # the old link says off as it closes
    server.osc.out.send("off")
    assert messages() == [("/other/off", [])]
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as taken:
        taken.bind(("127.0.0.1", first))                                    # the old port was let go
        assert "in use" in change(hear_port=first)["problem"]
    with pytest.raises(urllib.error.HTTPError):
        change(send_port=1)
    with pytest.raises(urllib.error.HTTPError):                             # as another web site could send it
        urllib.request.urlopen(urllib.request.Request(address, b"{}", {"Content-Type": "text/plain"}))
    change(on=False)
    assert server.osc.out is None
    server.shutdown()
    server.server_close()
