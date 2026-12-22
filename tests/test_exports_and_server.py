"""The exports, read back with nothing assumed about how they were written, and the server's answers."""

import io
import json
import threading
import urllib.error
import urllib.request
import wave
import zipfile

import numpy as np
import pytest

from xen_tiv import api, browser, site
from xen_tiv.server import make_server
from xen_tiv.tone import SAMPLE_RATE, render, wav_bytes


def _samples(wav: bytes) -> np.ndarray:
    with wave.open(io.BytesIO(wav)) as file:
        assert (file.getnchannels(), file.getsampwidth(), file.getframerate()) == (1, 2, SAMPLE_RATE)
        return np.frombuffer(file.readframes(file.getnframes()), "<i2") / 32767


def test_wav_has_its_fundamentals_and_does_not_clip():
    chord = (261.0, 329.5, 392.25, 65.0)
    samples = _samples(wav_bytes(render([chord], 2.0)))
    assert 0.1 < np.abs(samples).max() < 1.0
    middle = samples[SAMPLE_RATE // 2 : SAMPLE_RATE * 3 // 2]
    spectrum = np.abs(np.fft.rfft(middle * np.hanning(len(middle))))        # one bin per Hz
    for hz in chord:
        near = spectrum[round(hz) - 3 : round(hz) + 4]
        assert abs(int(near.argmax()) - 3) <= 1 and near.max() > 20 * np.median(spectrum)


def test_wav_starts_and_ends_in_silence():
    samples = _samples(wav_bytes(render([(300.0,), (400.0,)], 0.5)))
    assert abs(samples[0]) < 1e-3 and abs(samples[-1]) < 1e-3


@pytest.fixture(scope="module")
def get():
    server = make_server(0)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def fetch(address: str) -> bytes:
        with urllib.request.urlopen(f"http://127.0.0.1:{server.server_address[1]}{address}") as reply:
            return reply.read()

    yield fetch
    server.shutdown()
    server.server_close()


def test_the_page_and_its_files(get):
    for name in ("", "page.css", "flexoki.css", "page.js", "progression.js", "player.js", "synth.js",
                 "server.js", "two_handles.js", "tabs.js", "comparison.js"):
        assert get("/" + name)


def test_a_path_gives_the_same_chords_as_the_progression_it_follows(get):
    made = json.loads(get("/api/progression?seed=3&tuning=just&bass=1"))["chords"]
    for chord in made:
        del chord["tension"]            # a progression's own; the rest is the same
    path = ",".join(f"{c['root']}:{'-'.join(map(str, c['shape']))}" for c in made[:5])
    current = json.loads(get(f"/api/current?path={path}&tuning=just&bass=1"))
    assert current.pop("before") == made[3]
    assert current == made[4]


def test_replacing_a_chord_keeps_the_others(get):
    def path_of(chords):
        return ",".join(f"{c['root']}:{'-'.join(map(str, c['shape']))}" for c in chords)

    made = json.loads(get("/api/progression?seed=3"))["chords"]
    assert json.loads(get(f"/api/progression?path={path_of(made)}"))["chords"] == made
    calm, tense = (json.loads(get(f"/api/replace?path={path_of(made)}&place=3&target={target}"))["chords"]
                   for target in (0.1, 0.9))
    assert calm[3]["tension"] < tense[3]["tension"]
    for edited in (calm, tense):
        assert [c["shape"] for i, c in enumerate(edited) if i != 3] == [c["shape"] for i, c in enumerate(made) if i != 3]
        assert all(0.12 <= edited[i]["distance"] <= 0.7 for i in (3, 4))


def test_the_comparison_on_the_page_is_the_one_printed(get):
    shown = json.loads(get("/api/comparison"))
    assert round(shown["weights_correlation"], 3) == 0.933
    assert {k: round(v, 3) for k, v in shown["ratings_correlation"].items()} == {"derived": 0.890, "published": 0.995}


def test_exports_hold_the_progression(get):
    made = json.loads(get("/api/progression?seed=3&tuning=just&bass=1"))["chords"]
    same = "seed=3&tuning=just&bass=1&seconds=0.5"
    assert len(_samples(get(f"/api/progression.wav?{same}"))) == round((8 * 0.5 + 0.25) * SAMPLE_RATE)
    assert json.loads(get("/api/progression?seed=3&tuning=just"))["chords"][0]["bass"] is None      # off unless asked for
    saved = json.loads(get(f"/api/progression.json?{same}&scale=Rast&scale_root=5&least=0&tension=0.1,0.5,0.9"))
    assert saved["settings"]["mode"] == "Rast" and saved["settings"]["mode_root"] == 5
    assert saved["settings"]["tension"] == [0.1, 0.5, 0.9] and saved["settings"]["seconds"] == 0.5
    saved = json.loads(get(f"/api/progression.json?{same}"))
    for kept, chord in zip(saved["chords"], made, strict=True):
        assert [v["hz"] for v in kept["voices"]] == pytest.approx([n["hz"] for n in chord["notes"]], abs=1e-4)
        assert kept["bass"]["hz"] == pytest.approx(chord["bass"]["hz"], abs=1e-4)


@pytest.mark.parametrize("address", [
    "/api/chords?size=9", "/api/chords?least=0.6&most=0.5", "/api/current?path=0:0-1", "/api/current?path=x",
    "/api/next", "/api/progression?length=1", "/api/progression?seed=1.5", "/api/progression?tuning=drifting",
    "/api/progression?least=0.9&most=1", "/api/chords?least=nan",
])
def test_bad_requests_are_answered_with_a_sentence(get, address):
    with pytest.raises(urllib.error.HTTPError) as problem:
        get(address)
    assert problem.value.code == 400 and json.load(problem.value)["error"]


def test_nothing_outside_the_page_folder_is_served(get):
    for address in ("/../api.py", "/nothing.html", "/api/nothing"):
        with pytest.raises(urllib.error.HTTPError) as problem:
            get(address)
        assert problem.value.code == 404


def test_the_browser_gives_the_same_answers_as_the_server(get):
    query = {"seed": "3", "tuning": "just", "bass": "1"}
    assert json.loads(browser.answer("/api/progression", json.dumps(query))) == json.loads(get("/api/progression?seed=3&tuning=just&bass=1"))
    assert "error" in json.loads(browser.answer("/api/progression", '{"length": "99"}'))
    body, name, kind = browser.file("/api/progression.json", json.dumps(query))
    assert (body, name, kind) == (get("/api/progression.json?seed=3&tuning=just&bass=1"), "xen-tiv-3.json", "application/json")


def test_the_web_site_is_complete(tmp_path):
    site.build(tmp_path / "site")
    page = (tmp_path / "site" / "index.html").read_text()
    assert 'data-python="browser"' in page and (tmp_path / "site" / "piano" / "C4.mp3").exists()
    with zipfile.ZipFile(tmp_path / "site" / "xen_tiv.zip") as package:
        assert {"xen_tiv/__init__.py", "xen_tiv/api.py", "xen_tiv/browser.py"} <= set(package.namelist())
    with pytest.raises(ValueError):
        site.build(tmp_path / "site")                           # never over something already there


def test_the_chord_list_shows_what_just_intonation_does_to_roughness():
    listed = {tuple(row["shape"]): row for row in api.chords({"size": "3", "least": "0", "most": "1"})["rows"]}
    major = api.current({"size": "3", "path": "0:0-10-18"})["roughness"]
    assert listed[0, 10, 18]["just_change"] == pytest.approx(major["just"] / major["equal"] - 1)
    assert all((row["just_change"] is None) == (row["reading"] == "") for row in listed.values())
