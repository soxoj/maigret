import logging

from utils import import_sites


def _logger():
    return logging.getLogger("test-import-sites")


def test_run_site_checks_collects_passing_sites(monkeypatch):
    async def fake_check(site, sem, logger, ok, bad, ok_sites):
        ok_sites.append(site)

    monkeypatch.setattr(import_sites, "check_and_add_maigret_site", fake_check)
    got = import_sites.run_site_checks(["a", "b", "c"], _logger(), [], [])
    assert sorted(got) == ["a", "b", "c"]


def test_run_site_checks_survives_a_failing_site(monkeypatch):
    async def fake_check(site, sem, logger, ok, bad, ok_sites):
        if site == "bad":
            raise TimeoutError("site timed out")
        ok_sites.append(site)

    monkeypatch.setattr(import_sites, "check_and_add_maigret_site", fake_check)
    got = import_sites.run_site_checks(["ok1", "bad", "ok2"], _logger(), [], [])
    assert sorted(got) == ["ok1", "ok2"]


def test_run_site_checks_ticks_progress(monkeypatch):
    async def fake_check(site, sem, logger, ok, bad, ok_sites):
        ok_sites.append(site)

    monkeypatch.setattr(import_sites, "check_and_add_maigret_site", fake_check)
    ticks = []
    import_sites.run_site_checks(["a", "b"], _logger(), [], [], progress=lambda: ticks.append(1))
    assert len(ticks) == 2
