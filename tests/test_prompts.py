"""ask() answers for the person who is not there."""

import io

from maigret.prompts import ask, stdin_is_interactive


class TtyStream(io.StringIO):
    """A stream that claims to be a terminal."""

    def isatty(self):
        return True


def test_a_pipe_is_not_a_terminal():
    assert stdin_is_interactive(io.StringIO()) is False


def test_a_closed_stream_is_not_a_terminal():
    stream = io.StringIO()
    stream.close()

    assert stdin_is_interactive(stream) is False


def test_an_object_without_isatty_is_not_a_terminal():
    assert stdin_is_interactive(object()) is False


def test_a_terminal_is_a_terminal():
    assert stdin_is_interactive(TtyStream()) is True


def test_ask_returns_the_default_when_the_stream_is_empty(monkeypatch, capsys):
    def eof(question):
        raise EOFError

    monkeypatch.setattr("builtins.input", eof)

    assert ask("save? [Yn]\n", default="n", stream=io.StringIO()) == "n"
    # the prompt line must end cleanly rather than running into the next output
    assert capsys.readouterr().out == "\n"


def test_ask_returns_the_default_when_the_stream_is_closed(monkeypatch):
    def closed(question):
        raise ValueError("I/O operation on closed file")

    monkeypatch.setattr("builtins.input", closed)

    assert ask("save? [Yn]\n", default="n", stream=io.StringIO()) == "n"


def test_ask_reads_an_answer_piped_into_a_pipe(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda question: " y ")

    assert ask("save? [Yn]\n", default="n", stream=io.StringIO()) == "y"


def test_ask_returns_what_was_typed_at_a_terminal(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda question: "n")

    assert ask("save? [Yn]\n", default="y", stream=TtyStream()) == "n"


def test_a_blank_answer_means_the_default(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda question: "")

    assert ask("save? [Yn]\n", default="y", stream=TtyStream()) == "y"
