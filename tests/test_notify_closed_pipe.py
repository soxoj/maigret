"""What the console notifier does when the reader of its output goes away.

`maigret USER | head` closes the pipe after the last line it wants, and the next
write raised BrokenPipeError: the run finished as a traceback in the middle of
the user's terminal and its exit code was a failure. Output is dropped from
that point instead.
"""

import errno
import sys

import pytest

from maigret import notify as notify_module
from maigret.errors import CheckError
from maigret.notify import QueryNotifyPrint
from maigret.result import MaigretCheckResult, MaigretCheckStatus


def claimed(ids_data=None, site_name="TEST_SITE", url="http://example.com/test"):
    result = MaigretCheckResult(
        username="test",
        status=MaigretCheckStatus.CLAIMED,
        site_name=site_name,
        site_url_user=url,
    )
    result.ids_data = ids_data
    return result


def unknown(error_text, site_name="TEST_SITE"):
    result = MaigretCheckResult(
        username="test",
        status=MaigretCheckStatus.UNKNOWN,
        site_name=site_name,
        site_url_user="http://example.com/test",
    )
    result.error = CheckError("Type", error_text)
    return result


# --- a reader that goes away -------------------------------------------------


class _ClosedPipe:
    """stdout whose reader has exited, as in `maigret USER | head`."""

    encoding = "utf-8"

    def write(self, text):
        raise BrokenPipeError(errno.EPIPE, "Broken pipe")

    def flush(self):
        pass

    def isatty(self):
        return False


def test_closed_pipe_does_not_raise(monkeypatch):
    """The traceback that used to follow `| head` was the whole output the
    user saw, and the run's exit code was a failure."""
    monkeypatch.setattr(notify_module, "_STDOUT_GONE", False, raising=False)
    monkeypatch.setattr(sys, "stdout", _ClosedPipe())

    n = QueryNotifyPrint(color=False)
    n.update(claimed())  # must not raise
    assert notify_module._STDOUT_GONE is True


def test_output_is_dropped_after_the_pipe_closes(monkeypatch):
    monkeypatch.setattr(notify_module, "_STDOUT_GONE", False, raising=False)
    monkeypatch.setattr(sys, "stdout", _ClosedPipe())

    n = QueryNotifyPrint(color=False)
    n.update(claimed())
    # Every later line of the run goes through the same closed stream.
    n.start("bob")
    n.warning("too many errors")
    n.info("short text report")
    n.enrich("VK: https://vk.com/x")
    n.update(unknown("reason"))


def test_banners_are_dropped_after_the_pipe_closes(monkeypatch, capsys):
    monkeypatch.setattr(notify_module, "_STDOUT_GONE", False, raising=False)
    monkeypatch.setattr(sys, "stdout", _ClosedPipe())

    notify_module.print_intro_banner(no_color=True)
    notify_module.print_donate_banner(no_color=True)
    assert capsys.readouterr().out == ""


def test_a_real_io_error_is_not_swallowed(monkeypatch):
    """Only a reader that went away is expected; a broken disk or a full
    filesystem still has to be reported."""

    class _FailingStream:
        encoding = "utf-8"

        def write(self, text):
            raise OSError(errno.EIO, "Input/output error")

        def flush(self):
            pass

        def isatty(self):
            return False

    monkeypatch.setattr(notify_module, "_STDOUT_GONE", False, raising=False)
    monkeypatch.setattr(sys, "stdout", _FailingStream())

    with pytest.raises(OSError):
        notify_module._print_encodable("hello")


class _AsciiStdoutWithAFailingWrite:
    """stdout whose encoding cannot hold the text, and whose write then fails
    for a real reason, the way a redirected run behaves when the filesystem
    fills up mid-scan."""

    encoding = "ascii"

    def __init__(self, error):
        self.error = error

    def write(self, text):
        text.encode("ascii")  # raises UnicodeEncodeError for non-ASCII text
        raise self.error

    def flush(self):
        pass

    def isatty(self):
        return False


def test_non_ascii_retry_keeps_a_real_write_error(monkeypatch):
    """The retry after UnicodeEncodeError caught every OSError, so a full disk
    on the second write was treated as a closed pipe: silent, and the rest of
    the run's output dropped. Only EPIPE/EBADF mean the reader went away."""
    monkeypatch.setattr(notify_module, "_STDOUT_GONE", False, raising=False)
    monkeypatch.setattr(
        sys,
        "stdout",
        _AsciiStdoutWithAFailingWrite(OSError(errno.ENOSPC, "No space left on device")),
    )

    with pytest.raises(OSError) as raised:
        notify_module._print_encodable("привет")

    assert raised.value.errno == errno.ENOSPC
    assert notify_module._STDOUT_GONE is False


def test_non_ascii_retry_on_a_closed_pipe_stays_quiet(monkeypatch):
    """The same retry path, with the reader gone: that one is expected."""
    monkeypatch.setattr(notify_module, "_STDOUT_GONE", False, raising=False)
    monkeypatch.setattr(
        sys,
        "stdout",
        _AsciiStdoutWithAFailingWrite(BrokenPipeError(errno.EPIPE, "Broken pipe")),
    )

    notify_module._print_encodable("привет")

    assert notify_module._STDOUT_GONE is True
