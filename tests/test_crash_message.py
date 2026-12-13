"""run() turns an unexpected exception into a short message, not a traceback."""

import sys

import pytest

from maigret import maigret as maigret_module
from maigret.__version__ import __version__


def crash_with(monkeypatch, exc, argv=('maigret', 'user')):
    async def main():
        raise exc

    monkeypatch.setattr(maigret_module, 'main', main)
    monkeypatch.setattr(sys, 'argv', list(argv))


def test_crash_prints_a_short_message(monkeypatch, capsys):
    crash_with(monkeypatch, ValueError('boom'))

    with pytest.raises(SystemExit) as e:
        maigret_module.run()

    assert e.value.code == 1
    out, err = capsys.readouterr()
    assert f'Maigret {__version__} crashed: ValueError: boom' in out
    assert 'https://github.com/soxoj/maigret/issues/new' in out
    assert 'with -d' in out
    assert 'Traceback' not in out + err


@pytest.mark.parametrize('flag', ['-d', '-vvv', '--debug'])
def test_debug_flags_keep_the_traceback(monkeypatch, capsys, flag):
    crash_with(monkeypatch, ValueError('boom'), argv=('maigret', 'user', flag))

    with pytest.raises(ValueError, match='boom'):
        maigret_module.run()

    assert 'crashed' not in capsys.readouterr().out


@pytest.mark.parametrize('flag', ['-v', '-vv', '--verbose', '--info'])
def test_verbose_flags_alone_do_not_bring_the_traceback_back(monkeypatch, flag):
    crash_with(monkeypatch, ValueError('boom'), argv=('maigret', 'user', flag))

    with pytest.raises(SystemExit):
        maigret_module.run()


def test_ctrl_c_is_still_reported_as_an_interrupt(monkeypatch, capsys):
    crash_with(monkeypatch, KeyboardInterrupt())

    with pytest.raises(SystemExit) as e:
        maigret_module.run()

    assert e.value.code == 1
    out = capsys.readouterr().out
    assert 'Maigret is interrupted.' in out and 'crashed' not in out


@pytest.mark.parametrize('code', [0, 2])
def test_exit_codes_from_argument_parsing_pass_through(monkeypatch, capsys, code):
    """--help exits 0 and a bad argument exits 2; neither is a crash."""
    crash_with(monkeypatch, SystemExit(code))

    with pytest.raises(SystemExit) as e:
        maigret_module.run()

    assert e.value.code == code
    assert 'crashed' not in capsys.readouterr().out


def test_a_clean_run_prints_nothing_and_does_not_exit(monkeypatch, capsys):
    async def main():
        return None

    monkeypatch.setattr(maigret_module, 'main', main)
    maigret_module.run()
    assert capsys.readouterr().out == ''
