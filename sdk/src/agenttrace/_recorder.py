"""The two things developers use: trace() for a whole run, @tool for one step."""

import contextvars
import functools
import inspect
import logging
import time
import uuid
from datetime import datetime, timezone

from . import _replay, _sender
from ._masking import clean

log = logging.getLogger("agenttrace")

# Remembers which run is active, so @tool knows where to add its step.
# A normal global variable would mix up two users asking at the same time;
# a ContextVar keeps a separate value for each thread and each async task.
_current_run = contextvars.ContextVar("agenttrace_current_run", default=None)


def trace(agent, question):
    """Record everything inside a "with" block as one run.

        with agenttrace.trace("order-bot", question) as run:
            run.answer = my_agent(question)
    """
    return Run(agent, question)


class Run:
    def __init__(self, agent, question):
        self.id = str(uuid.uuid4())
        self.agent = agent
        self.question = question
        self.answer = None
        self.steps = []

    def __enter__(self):  # runs when the "with" block starts
        self._started_at = datetime.now(timezone.utc)
        self._timer = time.perf_counter()
        self._token = _current_run.set(self)
        return self

    def __exit__(self, error_type, error, traceback):  # runs when it ends
        try:
            _current_run.reset(self._token)
            finished = {
                "id": self.id,
                "agent": _safe_copy(self.agent),
                "question": _safe_copy(self.question),
                "steps": list(self.steps),
                "answer": _safe_copy(self.answer),
                "error": _describe(error),
                "started_at": self._started_at.isoformat(),
                "duration_ms": _ms_since(self._timer),
            }
            if _replay.current:
                _replay.current.runs.append(finished)
            else:
                _sender.send(finished)
        except Exception as problem:
            log.warning("AgentTrace could not record a run: %s", problem)
        return False  # let the app's own error, if any, continue as normal


def tool(func):
    """Record each call to a function: its inputs, and its result or error.

    Calls made outside a trace() block run normally and are not recorded.
    """
    # An "async def" function needs an async wrapper, so there are two versions.
    if inspect.iscoroutinefunction(func):

        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            step = _start_step(func, args, kwargs)
            try:
                if _replay.current:
                    result = _saved_result(func, args, kwargs)
                else:
                    result = await func(*args, **kwargs)
            except BaseException as error:
                _finish_step(step, error=error)
                raise
            _finish_step(step, result=result)
            return result

        return async_wrapper

    @functools.wraps(func)  # keeps the original function's name and help text
    def wrapper(*args, **kwargs):
        step = _start_step(func, args, kwargs)
        try:
            if _replay.current:
                result = _saved_result(func, args, kwargs)
            else:
                result = func(*args, **kwargs)
        except BaseException as error:
            _finish_step(step, error=error)
            raise  # the app must still see its own error
        _finish_step(step, result=result)
        return result

    return wrapper


def _saved_result(func, args, kwargs):
    """Used while replaying a test, instead of calling the real function."""
    inputs = _safe_copy(_name_inputs(func, args, kwargs))
    return _replay.current.result_for(func.__name__, inputs)


def _start_step(func, args, kwargs):
    run = _current_run.get()
    if run is None or not _sender.is_on():
        return None
    step = {
        "tool": func.__name__,
        "inputs": _safe_copy(_name_inputs(func, args, kwargs)),
        "result": None,
        "error": None,
        "duration_ms": None,
    }
    run.steps.append(step)
    # The timer is kept beside the step because it isn't part of the recording.
    return step, time.perf_counter()


def _finish_step(started, result=None, error=None):
    if started is None:
        return
    step, timer = started
    step["duration_ms"] = _ms_since(timer)
    step["result"] = _safe_copy(result)
    step["error"] = _describe(error)


def _name_inputs(func, args, kwargs):
    """Match values to parameter names: get_order(512) gives {"order_id": 512}.

    Names make the recording readable, and hiding fields depends on them.
    """
    try:
        return dict(inspect.signature(func).bind(*args, **kwargs).arguments)
    except (TypeError, ValueError):
        # Wrong inputs: the function itself is about to raise a clear error.
        return {}


def _safe_copy(value):
    try:
        return clean(value, _sender.hidden_fields())
    except Exception:
        return "[could not record]"


def _describe(error):
    if error is None:
        return None
    try:
        return f"{type(error).__name__}: {error}"
    except Exception:
        return type(error).__name__


def _ms_since(timer):
    return round((time.perf_counter() - timer) * 1000, 2)
