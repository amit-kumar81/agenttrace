"""Compares an answer with the data the tools returned. Ordinary code, no AI.

Each check gives a result:
  pass  a rule or expected text matched
  warn  worth a look, but not proof of a mistake
  fail  the answer is wrong, or the agent crashed

Only the developer's own rules and expected texts can give a "pass". Without
them we can't know that an answer is right, so the run stays "not_checked".
"""

import json
import re

# 512, 1200.5, 1,200 and Indian style 1,20,000. Skips digits inside a word (A12).
NUMBER = re.compile(r"(?<![\w.])(?:\d{1,3}(?:,\d{2,3})*,\d{3}|\d+)(?:\.\d+)?")
LIST_MARKER = re.compile(r"^\s*\d+[.)]\s", re.MULTILINE)  # "1. " at the start of a line


def check_run(question, steps, answer, error, rules, expected=()):
    """Run every check. rules is a list of {"tool": ..., "field": ...}."""
    text = as_text(answer)
    checks = []
    if error:
        checks.append(_check("Agent finished", "fail", f"The agent stopped with an error: {error}"))
    checks += _check_tool_errors(steps)
    checks += _check_repeated_calls(steps)
    checks += _check_numbers(question, steps, text)
    checks += _check_rules(steps, text, rules)
    for value in expected:
        found = mentions(text, value)
        message = f'The answer {"includes" if found else "should include"} "{value}"'
        checks.append(_check("Expected answer", "pass" if found else "fail", message))
    return checks


def run_status(checks):
    """Sum up a run's checks in one word. The most serious result wins."""
    results = {check["result"] for check in checks}
    if "fail" in results:
        return "failed"
    if "warn" in results:
        return "warning"
    return "passed" if "pass" in results else "not_checked"


def _check(name, result, message):
    return {"name": name, "result": result, "message": message}


def _check_tool_errors(steps):
    return [
        _check("Tool worked", "warn", f'{step["tool"]} failed: {step["error"]}')
        for step in steps
        if step.get("error")
    ]


def _check_repeated_calls(steps):
    counts = {}
    for step in steps:
        call = (step["tool"], json.dumps(step.get("inputs"), sort_keys=True))
        counts[call] = counts.get(call, 0) + 1
    return [
        _check("No repeated calls", "warn", f"{tool} was called {count} times with the same inputs")
        for (tool, _), count in counts.items()
        if count > 1
    ]


def _check_numbers(question, steps, text):
    """Warn about numbers in the answer that the agent was never given.

    Only a warning: the agent may have correctly added two numbers together.
    """
    given = numbers_in(as_text(question))
    for step in steps:
        given += numbers_in(as_text(step.get("inputs"))) + numbers_in(as_text(step.get("result")))
        given += _list_lengths(step.get("result"))  # so "there are 3 orders" is fine

    unknown = []
    for written in NUMBER.findall(LIST_MARKER.sub("", text)):
        number, decimals = _parse(written)
        # Compare at the answer's own precision: 92.5 matches 92.4567 in the data.
        if number not in {round(value, decimals) for value in given} and written not in unknown:
            unknown.append(written)
    if not unknown:
        return []
    message = "Not in the question or the returned data: " + ", ".join(unknown[:10])
    return [_check("Numbers match the data", "warn", message)]


def _check_rules(steps, text, rules):
    checks = []
    for rule in rules:
        name = f'Answer uses {rule["tool"]}: {rule["field"]}'
        for step in steps:
            if step["tool"] != rule["tool"] or step.get("error"):
                continue
            value = _get_field(step.get("result"), rule["field"])
            if isinstance(value, bool) or not isinstance(value, (str, int, float)) or value == "":
                message = f'No text or number found at "{rule["field"]}" in the data'
                checks.append(_check(name, "warn", message))
            elif value == "[hidden]":
                checks.append(_check(name, "warn", "This field is hidden, so it can't be compared"))
            elif mentions(text, value):
                checks.append(_check(name, "pass", f'The data says "{value}" and so does the answer'))
            else:
                message = f'The data says "{value}", but the answer doesn\'t'
                checks.append(_check(name, "fail", message))
    return checks


def _get_field(data, path):
    """Follow a path such as "status" or "workers.0.name" into the data."""
    for part in path.split("."):
        if isinstance(data, dict) and part in data:
            data = data[part]
        elif isinstance(data, list) and part.isdecimal() and int(part) < len(data):
            data = data[int(part)]
        else:
            return None
    return data


def mentions(text, value):
    """Does the text contain this value as whole words, ignoring capitals?"""
    if isinstance(value, (int, float)):
        for written in NUMBER.findall(text):
            number, decimals = _parse(written)
            if number == round(abs(value), decimals):
                return True
        return False
    return re.search(rf"(?<!\w){re.escape(_plain(value))}(?!\w)", _plain(text)) is not None


def _plain(text):
    # Data often says "in_transit" where a sentence says "in transit".
    return re.sub(r"[\s_-]+", " ", text).strip().casefold()


def numbers_in(text):
    return [_parse(written)[0] for written in NUMBER.findall(text)]


def _parse(written):
    """Return the number and how many decimals it was written with."""
    return float(written.replace(",", "")), len(written.partition(".")[2])


def _list_lengths(data):
    if isinstance(data, dict):
        return [length for item in data.values() for length in _list_lengths(item)]
    if isinstance(data, list):
        return [float(len(data))] + [length for item in data for length in _list_lengths(item)]
    return []


def as_text(value):
    if isinstance(value, str):
        return value
    # The spaces matter: without them "[1,200]" would read as the number 1,200.
    return "" if value is None else json.dumps(value, ensure_ascii=False)
