"""Questions the CLI asks, and what to do when nobody is there to answer.

A few places in Maigret stop and ask a question: whether to save a self-check
result, and the whole --submit dialog. Those questions assume a person at a
terminal. Under cron, Docker, CI or an agent driving the CLI, stdin is a pipe,
/dev/null or closed, and input() raises EOFError in the middle of a finished
run: the work is done, the answer cannot be read, and the process dies with a
traceback instead of a usable result.

`ask` gives those call sites one way to ask: a piped answer is still read, and
a stream that has nothing to say falls back to the caller's default.
"""

import sys

__all__ = ["ask", "stdin_is_interactive"]


def stdin_is_interactive(stream=None) -> bool:
    """Report whether `stream` (stdin by default) is a terminal.

    A stream that is closed or has no fileno (a test double, an in-memory
    object) is not a terminal: it cannot answer a question either.
    """
    if stream is None:
        stream = sys.stdin
    try:
        return stream is not None and stream.isatty()
    except (AttributeError, ValueError):
        return False


def ask(question: str, default: str = "", stream=None) -> str:
    """Ask `question` and return the answer, or `default` if none can come.

    An answer piped into stdin is read like a typed one. A blank line means
    the default, and so does a stream that reaches EOF or is closed - the
    caller decides what the default should be when there is no terminal.
    """
    try:
        answer = input(question)
    except (EOFError, OSError, ValueError):
        print()
        return default
    answer = answer.strip()
    return answer or default
