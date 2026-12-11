import logging

from maigret.report import _build_maigret_graph
from maigret.result import MaigretCheckResult, MaigretCheckStatus
from maigret.sites import MaigretDatabase


def _graph(ids_data):
    status = MaigretCheckResult(
        'u', 'Site', 'https://s/u', MaigretCheckStatus.CLAIMED, ids_data=ids_data
    )
    results = [
        ('u', 'username', {'Site': {'status': status, 'url_user': 'https://s/u'}})
    ]
    return _build_maigret_graph(results, MaigretDatabase())


def test_value_starting_with_bracket_is_kept_as_text(caplog):
    with caplog.at_level(logging.ERROR):
        graph = _graph({'bio': '[dev] building things'})
    assert 'bio: [dev] building things' in graph.nodes
    assert not caplog.records


def test_list_repr_still_expands_to_items():
    graph = _graph({'links': "['https://a.example/x', 'https://b.example/y']"})
    assert "links: https://a.example/x" in graph.nodes
    assert "links: https://b.example/y" in graph.nodes
