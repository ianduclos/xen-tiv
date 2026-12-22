"""The program without a server, for the page when Python itself runs in the browser (Pyodide).

page/python_worker.js calls these two functions with the same addresses and
parameters it would send to `server.py`. Everything works except OSC, which
browsers cannot send.
"""

import json

from xen_tiv import api


def answer(address: str, query: str) -> str:
    """The JSON answer to a request, or {"error": ...} with a sentence for the page."""
    try:
        return json.dumps(api.ANSWERS[address](json.loads(query)))
    except api.BadRequest as problem:
        return json.dumps({"error": str(problem)})


def file(address: str, query: str) -> tuple[bytes, str, str]:
    """An export: its bytes, its name and its kind."""
    write, kind = api.FILES[address]
    body, name = write(json.loads(query))
    return body, name, kind
