"""Keep socid_extractor's own fields out of the graph, Neo4j and XMind reports."""

import zipfile

import networkx as nx

from maigret.report import (
    _build_maigret_graph,
    save_neo4j_report,
    save_xmind_report,
)
from maigret.result import MaigretCheckResult, MaigretCheckStatus
from maigret.sites import MaigretDatabase


def make_row(username, site_name, ids_data):
    url = f"https://{site_name.lower()}.example/{username}"
    status = MaigretCheckResult(
        username, site_name, url, MaigretCheckStatus.CLAIMED, ids_data=ids_data
    )
    return username, "username", {site_name: {"status": status, "url_user": url}}


def make_rows(**shared):
    """Two people on two forums that run the same engine."""
    return [
        make_row(
            "alice", "ForumA", {"fullname": "Alice", "_extractor": "phpBB", **shared}
        ),
        make_row("bob", "ForumB", {"fullname": "Bob", "_extractor": "phpBB", **shared}),
    ]


def test_graph_does_not_link_people_through_the_extractor_name():
    graph = _build_maigret_graph(make_rows(), MaigretDatabase())

    assert not [node for node in graph if node.startswith("_extractor")]
    assert not nx.has_path(graph, "username: alice", "username: bob")
    assert graph.has_edge("account: https://foruma.example/alice", "fullname: alice")


def test_graph_still_links_people_through_shared_profile_data():
    graph = _build_maigret_graph(make_rows(location="Oslo"), MaigretDatabase())

    assert nx.has_path(graph, "username: alice", "username: bob")


def test_neo4j_report_has_no_extractor_name(tmp_path):
    path = tmp_path / "report.cypher"
    save_neo4j_report(str(path), make_rows(), MaigretDatabase())

    content = path.read_text(encoding="utf-8")
    assert "fullname: alice" in content
    assert "_extractor" not in content


def test_xmind_report_has_no_extractor_name(tmp_path):
    path = tmp_path / "report.xmind"
    username, _, results = make_rows()[0]
    save_xmind_report(str(path), username, results)

    with zipfile.ZipFile(path) as archive:
        content = archive.read("content.xml").decode("utf-8")
    assert "fullname: Alice" in content
    assert "_extractor" not in content
