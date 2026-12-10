"""The PDF and graph report back ends are optional extras.

A default install must import the package, build the CLI and write every
other report format without reportlab, html5lib, pyvis or networkx present,
and the report paths that do need them must name the extra to install.
"""

import subprocess
import sys
from pathlib import Path

import pytest

from maigret import report


REPO_ROOT = Path(__file__).resolve().parent.parent


def run_without(module_names, script):
    """Run script in a fresh interpreter where these modules cannot import."""
    blocked = "\n".join(f"sys.modules[{name!r}] = None" for name in module_names)
    return subprocess.run(
        [sys.executable, "-c", f"import sys\n{blocked}\n{script}"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_package_imports_and_cli_builds_without_report_extras():
    result = run_without(
        ["reportlab", "html5lib", "platformdirs", "pyvis", "networkx"],
        """
import maigret
from maigret.maigret import setup_arguments_parser
from maigret.settings import Settings

settings = Settings()
loaded, error = settings.load()
assert loaded, error
args = setup_arguments_parser(settings).parse_args(['someuser'])
assert args.username == ['someuser']
print('cli-ok')
""",
    )
    assert result.returncode == 0, result.stderr
    assert "cli-ok" in result.stdout


def test_graph_report_names_the_extra_when_pyvis_is_missing(monkeypatch, tmp_path):
    monkeypatch.setitem(sys.modules, "pyvis", None)
    monkeypatch.setitem(sys.modules, "pyvis.network", None)

    with pytest.raises(report.GraphSupportUnavailable) as error:
        report.save_graph_report(tmp_path / "graph.html", [], None)

    assert "maigret[graph]" in str(error.value)
    assert not (tmp_path / "graph.html").exists()


def test_pdf_report_names_the_extra_when_pdf_stack_is_missing(monkeypatch, tmp_path):
    monkeypatch.setitem(sys.modules, "xhtml2pdf", None)

    with pytest.raises(report.PdfSupportUnavailable) as error:
        report.save_pdf_report(tmp_path / "report.pdf", {})

    assert "maigret[pdf]" in str(error.value)
