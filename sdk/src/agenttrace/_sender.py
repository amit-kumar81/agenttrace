"""Saves finished runs in the background, so the developer's app never waits.

The app puts each run in a queue. A separate thread takes runs out of the queue
and writes them to a file or sends them to the AgentTrace server.
"""

import atexit
import json
import logging
import queue
import threading
import urllib.request

log = logging.getLogger("agenttrace")

_settings = {"api_key": None, "url": None, "file": None, "hidden_fields": frozenset()}
_queue = queue.Queue(maxsize=1000)  # a limit, so a dead server can't fill the memory
_thread = None
_thread_lock = threading.Lock()


def init(api_key=None, url="http://localhost:8000", file=None, hide=()):
    """Choose where runs go. Call this once, when your app starts.

    api_key  your project's key; runs are sent to the server at url
    file     or a file path; each run is added to it as one line of JSON
    hide     field names to hide, such as ["phone", "email"]

    With neither api_key nor file, nothing is recorded.
    """
    if isinstance(hide, str):
        hide = [hide]
    _settings.update(
        api_key=api_key,
        url=url.rstrip("/"),
        file=file,
        hidden_fields=frozenset(name.lower() for name in hide),
    )


def is_on():
    return bool(_settings["api_key"] or _settings["file"])


def hidden_fields():
    return _settings["hidden_fields"]


def send(run):
    """Put one finished run in the queue and return immediately."""
    if not is_on():
        return
    _start_thread()
    try:
        _queue.put_nowait(run)
    except queue.Full:
        log.warning("AgentTrace dropped a run because too many are waiting to be sent")


def flush(timeout=5):
    """Wait until the runs queued so far are handled. True if done in time."""
    if _thread is None:
        return True
    # The thread handles things in order, so once it reaches this marker,
    # everything queued before it has been handled.
    marker = threading.Event()
    try:
        _queue.put_nowait(marker)
    except queue.Full:
        return False
    return marker.wait(timeout)


def _start_thread():
    global _thread
    with _thread_lock:
        if _thread is None or not _thread.is_alive():
            # daemon=True means this thread can't keep the app from closing.
            _thread = threading.Thread(target=_work, name="agenttrace", daemon=True)
            _thread.start()


def _work():
    while True:
        item = _queue.get()
        if isinstance(item, threading.Event):
            item.set()
            continue
        try:
            _deliver(item)
        except Exception as error:
            # Never crash the developer's app; just leave a note in its log.
            log.warning("AgentTrace could not save a run: %s", error)


def _deliver(run):
    if _settings["file"]:
        with open(_settings["file"], "a", encoding="utf-8") as output:
            output.write(json.dumps(run) + "\n")
    if _settings["api_key"]:
        request("POST", "/runs", run)


def request(method, path, body=None):
    """Send one request to the AgentTrace server and return its JSON answer."""
    if not _settings["api_key"]:
        raise RuntimeError("Call agenttrace.init(api_key=...) first")
    message = urllib.request.Request(
        _settings["url"] + path,
        data=None if body is None else json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + _settings["api_key"],
        },
        method=method,
    )
    # Free servers fall asleep and can take a minute to wake up. Waiting is fine
    # here, because recording happens in the background.
    with urllib.request.urlopen(message, timeout=90) as response:
        return json.loads(response.read() or "null")


# When the app closes, give the last runs a moment to get out.
atexit.register(flush, timeout=3)
