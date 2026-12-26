"""AgentTrace records what an AI agent did to answer a question.

This file is what runs on "import agenttrace". It only lists the names that
developers may use. The work happens in the files whose names start with "_".
"""

from ._recorder import tool, trace
from ._sender import flush, init
from ._testing import run_tests

__all__ = ["init", "tool", "trace", "flush", "run_tests"]
