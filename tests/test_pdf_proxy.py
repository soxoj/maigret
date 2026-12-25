import socket

import pytest

from maigret.report import save_pdf_report


@pytest.mark.parametrize("proxy", ["http://127.0.0.1:9999", None])
def test_pdf_pictures_do_not_bypass_the_proxy(tmp_path, monkeypatch, proxy):
    pytest.importorskip("xhtml2pdf")
    connections = []

    def spy(address, *args, **kwargs):
        connections.append(address)
        raise OSError("no real network in tests")

    monkeypatch.setattr(socket, "create_connection", spy)

    profile = {
        "found": True,
        "url_main": "http://example.com",
        "url_user": "http://example.com/alice",
        "status": {"tags": [], "ids_data": {"image": "http://1.1.1.1/photo.png"}},
    }
    context = {
        "username": "alice",
        "supposed_data": {},
        "results": [("alice", "username", {"Demo": profile})],
    }

    save_pdf_report(str(tmp_path / "test.pdf"), context, proxy=proxy)

    if proxy:
        assert connections == []
    else:
        assert connections != []
