"""Gives tools their saved results, so a test never calls the real services."""

import copy

# The replay in progress, or None. While it is set, @tool uses saved results.
# This is a normal global on purpose: even if the agent calls a tool in another
# thread, a test must never reach the real function.
current = None


class NotRecorded(Exception):
    """The agent made a tool call that the saved run doesn't contain."""


class SavedToolError(Exception):
    """The tool failed in the saved run, so it fails again in the replay."""


class Replay:
    def __init__(self, steps):
        self._saved = [{"step": step, "used": False} for step in steps]
        self.runs = []  # trace() puts finished runs here instead of sending them
        self.problem = None

    def result_for(self, tool, inputs):
        matches = [
            saved
            for saved in self._saved
            if saved["step"]["tool"] == tool and saved["step"]["inputs"] == inputs
        ]
        if not matches:
            # Kept here too, in case the agent catches the error and carries on.
            self.problem = f"{tool} was called with inputs that are not in the saved run: {inputs}"
            raise NotRecorded(self.problem)
        # The same call can appear twice with different results, so use them in
        # order. If the agent calls it more often than before, repeat the last.
        saved = next((match for match in matches if not match["used"]), matches[-1])
        saved["used"] = True
        if saved["step"]["error"]:
            raise SavedToolError(saved["step"]["error"])
        return copy.deepcopy(saved["step"]["result"])
