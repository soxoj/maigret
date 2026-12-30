"""Maigret reports test functions"""

import copy
import json
import os
import re
import subprocess
import sys
import textwrap
import zipfile
import pytest
from io import StringIO
from xml.etree import ElementTree

import xmind  # type: ignore[import-untyped]
from jinja2 import Template
from markupsafe import escape

from maigret.report import (
    filter_supposed_data,
    sort_report_by_data_points,
    _md_format_value,
    generate_csv_report,
    generate_markdown_report,
    generate_txt_report,
    save_csv_report,
    save_txt_report,
    save_json_report,
    save_markdown_report,
    save_xmind_report,
    save_html_report,
    save_pdf_report,
    generate_report_template,
    generate_report_context,
    generate_json_report,
    get_plaintext_report,
    MaigretGraph,
    _build_maigret_graph,
    _graph_to_cypher,
    _is_safe_report_image_url,
    _pdf_report_link_callback,
    _BLANK_IMAGE_PATH,
    _normalize_xmind_archive,
    save_graph_report,
)
from maigret.errors import CheckError
from maigret.result import MaigretCheckResult, MaigretCheckStatus
from maigret.sites import MaigretDatabase, MaigretSite

GOOD_RESULT = MaigretCheckResult('', '', '', MaigretCheckStatus.CLAIMED)
BAD_RESULT = MaigretCheckResult('', '', '', MaigretCheckStatus.AVAILABLE)

EXAMPLE_RESULTS = {
    'GitHub': {
        'username': 'test',
        'parsing_enabled': True,
        'url_main': 'https://www.github.com/',
        'url_user': 'https://www.github.com/test',
        'status': MaigretCheckResult(
            'test',
            'GitHub',
            'https://www.github.com/test',
            MaigretCheckStatus.CLAIMED,
            tags=['test_tag'],
        ),
        'http_status': 200,
        'is_similar': False,
        'rank': 78,
        'site': MaigretSite('test', {}),
    }
}

BROKEN_RESULTS = {
    'GitHub': {
        'username': 'test',
        'parsing_enabled': True,
        'url_main': 'https://www.github.com/',
        'url_user': 'https://www.github.com/test',
        'http_status': 200,
        'is_similar': False,
        'rank': 78,
        'site': MaigretSite('test', {}),
    }
}

ERROR_RESULTS = {
    'GitHub': {
        'username': 'test',
        'parsing_enabled': True,
        'url_main': 'https://www.github.com/',
        'url_user': 'https://www.github.com/test',
        'status': MaigretCheckResult(
            'test',
            'GitHub',
            'https://www.github.com/test',
            MaigretCheckStatus.UNKNOWN,
            error=CheckError('Request timeout', 'slow server'),
        ),
        'http_status': 0,
        'is_similar': False,
        'rank': 78,
        'site': MaigretSite('test', {}),
    }
}

GOOD_500PX_RESULT = copy.deepcopy(GOOD_RESULT)
GOOD_500PX_RESULT.tags = ['photo', 'us', 'global']
GOOD_500PX_RESULT.ids_data = {
    "uid": "dXJpOm5vZGU6VXNlcjoyNjQwMzQxNQ==",
    "legacy_id": "26403415",
    "username": "alexaimephotographycars",
    "name": "Alex Aim\u00e9",
    "website": "www.flickr.com/photos/alexaimephotography/",
    "facebook_link": " www.instagram.com/street.reality.photography/",
    "instagram_username": "alexaimephotography",
    "twitter_username": "Alexaimephotogr",
}

GOOD_REDDIT_RESULT = copy.deepcopy(GOOD_RESULT)
GOOD_REDDIT_RESULT.tags = ['news', 'us']
GOOD_REDDIT_RESULT.ids_data = {
    "reddit_id": "t5_1nytpy",
    "reddit_username": "alexaimephotography",
    "fullname": "alexaimephotography",
    "image": "https://styles.redditmedia.com/t5_1nytpy/styles/profileIcon_7vmhdwzd3g931.jpg?width=256&height=256&crop=256:256,smart&frame=1&s=4f355f16b4920844a3f4eacd4237a7bf76b2e97e",
    "is_employee": "False",
    "is_nsfw": "False",
    "is_mod": "True",
    "is_following": "True",
    "has_user_profile": "True",
    "hide_from_robots": "False",
    "created_at": "2019-07-10 12:20:03",
    "total_karma": "53959",
    "post_karma": "52738",
}

GOOD_IG_RESULT = copy.deepcopy(GOOD_RESULT)
GOOD_IG_RESULT.tags = ['photo', 'global']
GOOD_IG_RESULT.ids_data = {
    "instagram_username": "alexaimephotography",
    "fullname": "Alexaimephotography",
    "id": "6828488620",
    "image": "https://scontent-hel3-1.cdninstagram.com/v/t51.2885-19/s320x320/95420076_1169632876707608_8741505804647006208_n.jpg?_nc_ht=scontent-hel3-1.cdninstagram.com&_nc_ohc=jd87OUGsX4MAX_Ym5GX&tp=1&oh=0f42badd68307ba97ec7fb1ef7b4bfd4&oe=601E5E6F",
    "bio": "Photographer \nChild of fine street arts",
    "external_url": "https://www.flickr.com/photos/alexaimephotography2020/",
}

GOOD_TWITTER_RESULT = copy.deepcopy(GOOD_RESULT)
GOOD_TWITTER_RESULT.tags = ['social', 'us']

TEST = [
    (
        'alexaimephotographycars',
        'username',
        {
            '500px': {
                'username': 'alexaimephotographycars',
                'parsing_enabled': True,
                'url_main': 'https://500px.com/',
                'url_user': 'https://500px.com/p/alexaimephotographycars',
                'ids_usernames': {
                    'alexaimephotographycars': 'username',
                    'alexaimephotography': 'username',
                    'Alexaimephotogr': 'username',
                },
                'status': GOOD_500PX_RESULT,
                'http_status': 200,
                'is_similar': False,
                'rank': 2981,
            },
            'Reddit': {
                'username': 'alexaimephotographycars',
                'parsing_enabled': True,
                'url_main': 'https://www.reddit.com/',
                'url_user': 'https://www.reddit.com/user/alexaimephotographycars',
                'status': BAD_RESULT,
                'http_status': 404,
                'is_similar': False,
                'rank': 17,
            },
            'Twitter': {
                'username': 'alexaimephotographycars',
                'parsing_enabled': True,
                'url_main': 'https://www.twitter.com/',
                'url_user': 'https://twitter.com/alexaimephotographycars',
                'status': BAD_RESULT,
                'http_status': 400,
                'is_similar': False,
                'rank': 55,
            },
            'Instagram': {
                'username': 'alexaimephotographycars',
                'parsing_enabled': True,
                'url_main': 'https://www.instagram.com/',
                'url_user': 'https://www.instagram.com/alexaimephotographycars',
                'status': BAD_RESULT,
                'http_status': 404,
                'is_similar': False,
                'rank': 29,
            },
        },
    ),
    (
        'alexaimephotography',
        'username',
        {
            '500px': {
                'username': 'alexaimephotography',
                'parsing_enabled': True,
                'url_main': 'https://500px.com/',
                'url_user': 'https://500px.com/p/alexaimephotography',
                'status': BAD_RESULT,
                'http_status': 200,
                'is_similar': False,
                'rank': 2981,
            },
            'Reddit': {
                'username': 'alexaimephotography',
                'parsing_enabled': True,
                'url_main': 'https://www.reddit.com/',
                'url_user': 'https://www.reddit.com/user/alexaimephotography',
                'ids_usernames': {'alexaimephotography': 'username'},
                'status': GOOD_REDDIT_RESULT,
                'http_status': 200,
                'is_similar': False,
                'rank': 17,
            },
            'Twitter': {
                'username': 'alexaimephotography',
                'parsing_enabled': True,
                'url_main': 'https://www.twitter.com/',
                'url_user': 'https://twitter.com/alexaimephotography',
                'status': BAD_RESULT,
                'http_status': 400,
                'is_similar': False,
                'rank': 55,
            },
            'Instagram': {
                'username': 'alexaimephotography',
                'parsing_enabled': True,
                'url_main': 'https://www.instagram.com/',
                'url_user': 'https://www.instagram.com/alexaimephotography',
                'ids_usernames': {'alexaimephotography': 'username'},
                'status': GOOD_IG_RESULT,
                'http_status': 200,
                'is_similar': False,
                'rank': 29,
            },
        },
    ),
    (
        'Alexaimephotogr',
        'username',
        {
            '500px': {
                'username': 'Alexaimephotogr',
                'parsing_enabled': True,
                'url_main': 'https://500px.com/',
                'url_user': 'https://500px.com/p/Alexaimephotogr',
                'status': BAD_RESULT,
                'http_status': 200,
                'is_similar': False,
                'rank': 2981,
            },
            'Reddit': {
                'username': 'Alexaimephotogr',
                'parsing_enabled': True,
                'url_main': 'https://www.reddit.com/',
                'url_user': 'https://www.reddit.com/user/Alexaimephotogr',
                'status': BAD_RESULT,
                'http_status': 404,
                'is_similar': False,
                'rank': 17,
            },
            'Twitter': {
                'username': 'Alexaimephotogr',
                'parsing_enabled': True,
                'url_main': 'https://www.twitter.com/',
                'url_user': 'https://twitter.com/Alexaimephotogr',
                'status': GOOD_TWITTER_RESULT,
                'http_status': 400,
                'is_similar': False,
                'rank': 55,
            },
            'Instagram': {
                'username': 'Alexaimephotogr',
                'parsing_enabled': True,
                'url_main': 'https://www.instagram.com/',
                'url_user': 'https://www.instagram.com/Alexaimephotogr',
                'status': BAD_RESULT,
                'http_status': 404,
                'is_similar': False,
                'rank': 29,
            },
        },
    ),
]

SUPPOSED_BRIEF = """Search by username alexaimephotographycars returned 1 accounts. Found target's other IDs: alexaimephotography, Alexaimephotogr. Search by username alexaimephotography returned 2 accounts. Search by username Alexaimephotogr returned 1 accounts. Extended info extracted from 3 accounts."""
SUPPOSED_BROKEN_BRIEF = """Search by username alexaimephotographycars returned 0 accounts. Search by username alexaimephotography returned 2 accounts. Search by username Alexaimephotogr returned 1 accounts. Extended info extracted from 2 accounts."""

SUPPOSED_GEO = "Geo: us <span class=\"text-muted\">(3)</span>"
SUPPOSED_BROKEN_GEO = "Geo: us <span class=\"text-muted\">(2)</span>"

SUPPOSED_INTERESTS = "Interests: photo <span class=\"text-muted\">(2)</span>, news <span class=\"text-muted\">(1)</span>, social <span class=\"text-muted\">(1)</span>"
SUPPOSED_BROKEN_INTERESTS = "Interests: news <span class=\"text-muted\">(1)</span>, photo <span class=\"text-muted\">(1)</span>, social <span class=\"text-muted\">(1)</span>"


def test_maigret_graph_styles_nodes_and_escapes_titles():
    import networkx as nx

    G = nx.Graph()
    graph = MaigretGraph(G)
    username = graph.add_node('username', 'alice')
    account = graph.add_node('account', 'https://example.com/' + 'a' * 60)
    site = graph.add_node('site', 'Example')
    metadata = graph.add_node('bio', '<script>alert("x")</script> & details')

    assert G.nodes[username]['group'] == 'identity'
    assert G.nodes[account]['group'] == 'account'
    assert G.nodes[site]['group'] == 'site'
    assert G.nodes[metadata]['group'] == 'metadata'
    assert len(G.nodes[account]['label']) <= 48
    assert G.nodes[account]['label'].endswith('...')
    assert G.nodes[metadata]['title'] == (
        '<b>bio</b><br>&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt; &amp; details'
    )

    graph.link(username, account, 'Matched account')
    assert G.edges[username, account]['title'] == 'Matched account'


def test_maigret_graph_preserves_connected_topology():
    import networkx as nx

    long_account_url = 'https://example.com/users/' + 'a' * 100
    long_derived_username = 'b' * 110
    username_results = [
        (
            'alice',
            'username',
            {
                'Example': {
                    'status': MaigretCheckResult(
                        'alice',
                        'Example',
                        long_account_url,
                        MaigretCheckStatus.CLAIMED,
                        ids_data={'custom_username': long_derived_username},
                    ),
                    'url_user': long_account_url,
                }
            },
        ),
        (
            'bob',
            'username',
            {
                'Example': {
                    'status': MaigretCheckResult(
                        'bob',
                        'Example',
                        'https://example.com/users/bob',
                        MaigretCheckStatus.CLAIMED,
                    ),
                    'url_user': 'https://example.com/users/bob',
                }
            },
        ),
    ]

    G = _build_maigret_graph(username_results, MaigretDatabase())
    long_account_node = f'account: {long_account_url}'
    long_metadata_node = f'custom_username: {long_derived_username}'
    derived_identity_node = f'username: {long_derived_username}'
    site_node = 'site: Example'

    assert long_account_node in G
    assert len(G.nodes[long_account_node]['label']) <= 48
    assert long_metadata_node in G
    assert derived_identity_node in G
    assert site_node in G
    assert nx.is_connected(G)
    assert G.edges['username: alice', long_account_node]['title'] == 'Matched account'
    assert G.edges[long_account_node, site_node]['title'] == 'Hosted on site'
    assert all('title' in data for _, _, data in G.edges(data=True))


def test_save_graph_report_uses_dark_self_contained_visualization(tmp_path, default_db):
    filename = tmp_path / 'graph.html'

    save_graph_report(str(filename), TEST, default_db)

    graph_html = filename.read_text(encoding='utf-8')
    options_match = re.search(r'var options = (\{.*?\});', graph_html, re.DOTALL)
    assert options_match is not None
    options = json.loads(options_match.group(1))

    assert '#0f172a' in graph_html
    assert options['interaction']['navigationButtons'] is True
    assert options['edges']['smooth'] is False
    assert options['physics']['stabilization']['iterations'] == 200
    assert options['groups']['identity']['color']['background'] == '#7c3aed'
    assert options['groups']['metadata']['color']['background'] == '#2563eb'
    assert 'lib/bindings' not in graph_html


def test_generate_report_template():
    report_template, css = generate_report_template(is_pdf=True)

    assert isinstance(report_template, Template)
    assert isinstance(css, str)

    report_template, css = generate_report_template(is_pdf=False)

    assert isinstance(report_template, Template)
    assert css is None


def test_generate_csv_report():
    csvfile = StringIO()
    generate_csv_report('test', EXAMPLE_RESULTS, csvfile)

    csvfile.seek(0)
    data = csvfile.readlines()

    assert data == [
        'username,name,url_main,url_user,exists,http_status,error_reason\r\n',
        'test,GitHub,https://www.github.com/,https://www.github.com/test,Claimed,200,\r\n',
    ]


def test_generate_csv_report_skips_similar():
    csvfile = StringIO()
    generate_csv_report('test', _results_with_similar(), csvfile)

    rows = csvfile.getvalue().splitlines()[1:]
    assert [row.split(',')[1] for row in rows] == ['GitHub']


def test_generate_csv_report_broken():
    csvfile = StringIO()
    generate_csv_report('test', BROKEN_RESULTS, csvfile)

    csvfile.seek(0)
    data = csvfile.readlines()

    assert data == [
        'username,name,url_main,url_user,exists,http_status,error_reason\r\n',
        'test,GitHub,https://www.github.com/,https://www.github.com/test,Unknown,200,Unknown\r\n',
    ]


def test_generate_csv_report_error_reason():
    csvfile = StringIO()
    generate_csv_report('test', ERROR_RESULTS, csvfile)

    csvfile.seek(0)
    data = csvfile.readlines()

    assert data == [
        'username,name,url_main,url_user,exists,http_status,error_reason\r\n',
        'test,GitHub,https://www.github.com/,https://www.github.com/test,Unknown,0,Request timeout error: slow server\r\n',
    ]


def test_generate_neo4j_report():
    import networkx as nx

    G = nx.Graph()
    G.add_node("username: alice")
    G.add_node("account: https://github.com/alice")
    G.add_node("bio: o'brien\nbreak")  # tricky value: single quote + newline
    G.add_edge("username: alice", "account: https://github.com/alice")

    cypher = _graph_to_cypher(G)

    assert "CREATE CONSTRAINT maigret_node_name IF NOT EXISTS" in cypher
    assert cypher.count("MERGE (n:MaigretNode {name: ") == 3
    assert cypher.count("-[:LINKED_TO]->") == 1
    assert "SET n.type = 'username', n.label = 'alice'" in cypher

    # the value with a quote and a newline stays on one terminated line, escaped
    bio_lines = [ln for ln in cypher.splitlines() if "bio:" in ln]
    assert len(bio_lines) == 1
    assert bio_lines[0].endswith(";")
    assert "o\\'brien\\nbreak" in bio_lines[0]


def test_build_graph_accepts_non_string_identity_values():
    status = MaigretCheckResult(
        'user',
        'ExampleSite',
        'https://example.com/user',
        MaigretCheckStatus.CLAIMED,
        ids_data={
            'uid': 4242,
            'age': 30,
            'verified': True,
            'aliases': [1234, 'https://example.com/alias'],
            'metadata': {'source': 'api'},
            'image': 'https://example.com/avatar.png',
        },
    )
    results = [
        (
            'user',
            'username',
            {
                'ExampleSite': {
                    'status': status,
                    'url_user': 'https://example.com/user',
                }
            },
        )
    ]
    db = MaigretDatabase().update_site(
        MaigretSite('ExampleSite', {'url': 'https://example.com/{username}'})
    )

    graph = _build_maigret_graph(results, db)

    assert 'uid: 4242' in graph
    assert 'age: 30' in graph
    assert 'verified: True' in graph
    assert "metadata: {'source': 'api'}" in graph
    assert 'aliases: 1234' in graph
    assert 'username: alias' in graph
    assert graph.has_edge('account: https://example.com/user', 'age: 30')
    assert not any(str(node).startswith('image:') for node in graph)


def test_generate_txt_report():
    txtfile = StringIO()
    generate_txt_report('test', EXAMPLE_RESULTS, txtfile)

    txtfile.seek(0)
    data = txtfile.readlines()

    assert data == [
        'https://www.github.com/test\n',
        'Total Websites Username Detected On : 1',
    ]


def _results_with_similar():
    status = copy.deepcopy(GOOD_RESULT)
    status.site_url_user = 'https://other.com/search?q=test'
    similar = {
        **EXAMPLE_RESULTS['GitHub'],
        'url_user': status.site_url_user,
        'is_similar': True,
        'status': status,
    }
    return {**EXAMPLE_RESULTS, 'Similar': similar}


def test_generate_txt_report_skips_similar():
    txtfile = StringIO()
    generate_txt_report('test', _results_with_similar(), txtfile)

    assert txtfile.getvalue().splitlines() == [
        'https://www.github.com/test',
        'Total Websites Username Detected On : 1',
    ]


def test_generate_txt_report_broken():
    txtfile = StringIO()
    generate_txt_report('test', BROKEN_RESULTS, txtfile)

    txtfile.seek(0)
    data = txtfile.readlines()

    assert data == [
        'Total Websites Username Detected On : 0',
    ]


def test_generate_json_simple_report():
    jsonfile = StringIO()
    MODIFIED_RESULTS = dict(EXAMPLE_RESULTS)
    MODIFIED_RESULTS['GitHub2'] = EXAMPLE_RESULTS['GitHub']
    generate_json_report('test', MODIFIED_RESULTS, jsonfile, 'simple')

    jsonfile.seek(0)
    data = jsonfile.readlines()

    assert len(data) == 1
    assert list(json.loads(data[0]).keys()) == ['GitHub', 'GitHub2']


def test_generate_json_simple_report_broken():
    jsonfile = StringIO()
    MODIFIED_RESULTS = dict(BROKEN_RESULTS)
    MODIFIED_RESULTS['GitHub2'] = BROKEN_RESULTS['GitHub']
    generate_json_report('test', BROKEN_RESULTS, jsonfile, 'simple')

    jsonfile.seek(0)
    data = jsonfile.readlines()

    assert len(data) == 1
    assert list(json.loads(data[0]).keys()) == []


def test_generate_json_ndjson_report():
    jsonfile = StringIO()
    MODIFIED_RESULTS = dict(EXAMPLE_RESULTS)
    MODIFIED_RESULTS['GitHub2'] = EXAMPLE_RESULTS['GitHub']
    generate_json_report('test', MODIFIED_RESULTS, jsonfile, 'ndjson')

    jsonfile.seek(0)
    data = jsonfile.readlines()

    assert len(data) == 2
    assert json.loads(data[0])['sitename'] == 'GitHub'


def test_save_xmind_report():
    filename = 'report_test.xmind'
    save_xmind_report(filename, 'test', EXAMPLE_RESULTS)

    workbook = xmind.load(filename)
    sheet = workbook.getPrimarySheet()
    data = sheet.getData()

    assert data['title'] == 'test Analysis'
    assert data['topic']['title'] == 'test'
    assert len(data['topic']['topics']) == 2
    assert data['topic']['topics'][0]['title'] == 'Undefined'
    assert data['topic']['topics'][1]['title'] == 'test_tag'
    assert len(data['topic']['topics'][1]['topics']) == 1
    assert (
        data['topic']['topics'][1]['topics'][0]['label']
        == 'https://www.github.com/test'
    )


def test_save_xmind_report_groups_every_site_under_a_shared_tag(tmp_path):
    # EXAMPLE_RESULTS has a single site, so it cannot tell "filed under its tag"
    # apart from "filed under its tag only if it was the first site to use it".
    def claimed(site, url):
        return {
            'username': 'test',
            'parsing_enabled': True,
            'url_main': url,
            'url_user': url + 'test',
            'status': MaigretCheckResult(
                'test', site, url + 'test', MaigretCheckStatus.CLAIMED, tags=['dev']
            ),
            'http_status': 200,
            'is_similar': False,
            'rank': 1,
            'site': MaigretSite(site, {}),
        }

    results = {
        'GitHub': claimed('GitHub', 'https://github.com/'),
        'GitLab': claimed('GitLab', 'https://gitlab.com/'),
    }
    filename = str(tmp_path / 'shared_tag.xmind')
    save_xmind_report(filename, 'test', results)

    topics = xmind.load(filename).getPrimarySheet().getData()['topic']['topics']
    by_title = {t['title']: t.get('topics') or [] for t in topics}

    assert [t['label'] for t in by_title['dev']] == [
        'https://github.com/test',
        'https://gitlab.com/test',
    ]
    assert by_title['Undefined'] == []


def test_save_xmind_report_skips_similar(tmp_path):
    filename = str(tmp_path / 'similar.xmind')
    results = _results_with_similar()
    failed = copy.deepcopy(results['Similar'])
    failed['status'].status = MaigretCheckStatus.UNKNOWN
    failed['status'].error = CheckError('Connecting failure')
    results['Failed similar'] = failed
    save_xmind_report(filename, 'test', results)

    topics = xmind.load(filename).getPrimarySheet().getData()['topic']['topics']
    labels = [
        site['label'] for section in topics for site in section.get('topics') or []
    ]
    assert labels == ['https://www.github.com/test']


def test_save_xmind_report_adds_a_subtopic_for_each_list_value(tmp_path):
    filename = str(tmp_path / 'lists.xmind')
    results: dict = copy.deepcopy(EXAMPLE_RESULTS)
    # socid_extractor returns every field as a string
    results['GitHub']['status'].ids_data = {
        'links': "['https://a.example', 'https://b.example']",
        'bio': '[dev] at home',
    }
    save_xmind_report(filename, 'test', results)

    topics = xmind.load(filename).getPrimarySheet().getData()['topic']['topics']
    account = next(t for t in topics if t['title'] == 'test_tag')['topics'][0]
    assert [t['title'] for t in account['topics']] == [
        'links: https://a.example',
        'links: https://b.example',
        'bio: [dev] at home',
    ]


def test_xmind_report_has_complete_manifest_and_valid_zip(tmp_path):
    filename = tmp_path / 'unicode-report.xmind'

    save_xmind_report(filename, '测试-Élodie', EXAMPLE_RESULTS)

    with zipfile.ZipFile(filename) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        assert names.count('META-INF/manifest.xml') == 1
        manifest = ElementTree.fromstring(archive.read('META-INF/manifest.xml'))

    manifest_namespace = 'urn:xmind:xmap:xmlns:manifest:1.0'
    assert manifest.tag == f'{{{manifest_namespace}}}manifest'
    assert manifest.attrib == {'password-hint': ''}
    namespace = {'manifest': manifest_namespace}
    entries = manifest.findall('manifest:file-entry', namespace)
    assert [entry.attrib['full-path'] for entry in entries] == names
    assert all('media-type' in entry.attrib for entry in entries)
    assert all(
        entry.attrib['media-type'] == 'text/xml'
        for entry in entries
        if entry.attrib['full-path'].endswith('.xml')
    )

    workbook = xmind.load(str(filename))
    data = workbook.getPrimarySheet().getData()
    assert data['title'] == '测试-Élodie Analysis'
    assert data['topic']['title'] == '测试-Élodie'
    assert data['topic']['topics'][1]['title'] == 'test_tag'


def test_xmind_normalization_is_idempotent_and_preserves_members(tmp_path):
    filename = tmp_path / 'report.xmind'
    save_xmind_report(filename, 'test', EXAMPLE_RESULTS)
    with zipfile.ZipFile(filename, mode='a') as archive:
        archive.comment = b'Maigret XMind archive'

    with zipfile.ZipFile(filename) as archive:
        original_comment = archive.comment
        original_members = [
            (
                archive.read(info),
                info.filename,
                info.compress_type,
                info.date_time,
                info.comment,
                info.extra,
                info.create_system,
                info.create_version,
                info.extract_version,
                info.internal_attr,
                info.external_attr,
                info.flag_bits,
            )
            for info in archive.infolist()
            if info.filename != 'META-INF/manifest.xml'
        ]

    _normalize_xmind_archive(filename)
    normalized_once = filename.read_bytes()
    _normalize_xmind_archive(filename)

    with zipfile.ZipFile(filename) as archive:
        assert archive.testzip() is None
        assert archive.namelist().count('META-INF/manifest.xml') == 1
        normalized_comment = archive.comment
        normalized_members = [
            (
                archive.read(info),
                info.filename,
                info.compress_type,
                info.date_time,
                info.comment,
                info.extra,
                info.create_system,
                info.create_version,
                info.extract_version,
                info.internal_attr,
                info.external_attr,
                info.flag_bits,
            )
            for info in archive.infolist()
            if info.filename != 'META-INF/manifest.xml'
        ]

    assert normalized_comment == original_comment
    assert normalized_members == original_members
    assert filename.read_bytes() == normalized_once


def test_xmind_report_regeneration_drops_obsolete_archive_members(tmp_path):
    filename = tmp_path / 'report.xmind'
    save_xmind_report(filename, 'first', EXAMPLE_RESULTS)
    with zipfile.ZipFile(filename, mode='a') as archive:
        archive.writestr('obsolete.txt', b'stale report data')

    save_xmind_report(filename, 'second', EXAMPLE_RESULTS)

    with zipfile.ZipFile(filename) as archive:
        assert 'obsolete.txt' not in archive.namelist()
        assert archive.testzip() is None
    workbook = xmind.load(str(filename))
    assert workbook.getPrimarySheet().getData()['topic']['title'] == 'second'


def test_xmind_normalization_failure_is_atomic(tmp_path, monkeypatch):
    filename = tmp_path / 'report.xmind'
    save_xmind_report(filename, 'test', EXAMPLE_RESULTS)
    original = filename.read_bytes()

    monkeypatch.setattr(zipfile.ZipFile, 'testzip', lambda self: 'content.xml')

    with pytest.raises(ValueError, match='content.xml'):
        _normalize_xmind_archive(filename)

    assert filename.read_bytes() == original
    assert list(tmp_path.iterdir()) == [filename]


def test_xmind_normalization_flushes_through_a_writable_handle(tmp_path, monkeypatch):
    """The finished archive must be flushed through a writable handle.

    Windows implements os.fsync as FlushFileBuffers, which needs write access
    and raises EBADF on a handle opened read-only, so flushing through 'rb'
    made every XMind report fail there. POSIX permits it, so the Linux CI
    never saw it; asserting on the handle keeps this catchable there too.
    """
    filename = tmp_path / 'report.xmind'
    save_xmind_report(filename, 'test', EXAMPLE_RESULTS)

    real_open = open
    writable = []

    def recording_open(file, mode='r', *args, **kwargs):
        handle = real_open(file, mode, *args, **kwargs)
        writable.append(handle.writable())
        return handle

    # zipfile reaches for io.open, so this only intercepts the explicit
    # open() that report.py uses for the flush.
    monkeypatch.setattr('maigret.report.open', recording_open, raising=False)

    _normalize_xmind_archive(filename)

    assert writable == [True]
    with zipfile.ZipFile(filename) as archive:
        assert archive.testzip() is None
        assert archive.namelist().count('META-INF/manifest.xml') == 1


def test_save_xmind_report_broken():
    filename = 'report_test.xmind'
    save_xmind_report(filename, 'test', BROKEN_RESULTS)

    workbook = xmind.load(filename)
    sheet = workbook.getPrimarySheet()
    data = sheet.getData()

    assert data['title'] == 'test Analysis'
    assert data['topic']['title'] == 'test'
    assert len(data['topic']['topics']) == 2
    assert data['topic']['topics'][0]['title'] == 'Undefined'
    assert data['topic']['topics'][1]['title'] == 'Errors'
    assert data['topic']['topics'][1]['topics'][0]['title'] == 'GitHub: Unknown'


def test_save_xmind_report_error_reason():
    filename = 'report_test.xmind'
    save_xmind_report(filename, 'test', ERROR_RESULTS)

    workbook = xmind.load(filename)
    sheet = workbook.getPrimarySheet()
    data = sheet.getData()

    assert data['title'] == 'test Analysis'
    assert data['topic']['title'] == 'test'
    assert len(data['topic']['topics']) == 2
    assert data['topic']['topics'][0]['title'] == 'Undefined'
    assert data['topic']['topics'][1]['title'] == 'Errors'
    assert (
        data['topic']['topics'][1]['topics'][0]['title']
        == 'GitHub: Request timeout error: slow server'
    )
    assert (
        data['topic']['topics'][1]['topics'][0]['label']
        == 'https://www.github.com/test'
    )


def test_html_report():
    report_name = 'report_test.html'
    context = generate_report_context(TEST)
    save_html_report(report_name, context)

    report_text = open(report_name).read()

    # the HTML report escapes its context, so the brief is rendered with
    # HTML entities (e.g. the apostrophe in "target's")
    assert str(escape(SUPPOSED_BRIEF)) in report_text
    assert SUPPOSED_GEO in report_text
    assert SUPPOSED_INTERESTS in report_text


# profile data from scanned sites must be escaped so a planted payload cannot
# execute in the report
XSS_NAME_PAYLOAD = '<img src=x onerror=alert(document.domain)>'
XSS_IMAGE_PAYLOAD = 'x" onerror="alert(1)'
XSS_LINK_PAYLOAD = 'http://evil.example/"><script>alert(1)</script>'


def _xss_username_results():
    result = copy.deepcopy(GOOD_RESULT)
    result.tags = ['photo', 'us']
    result.ids_data = {
        "name": XSS_NAME_PAYLOAD,
        "bio": XSS_NAME_PAYLOAD,
        "image": XSS_IMAGE_PAYLOAD,
        "external_url": XSS_LINK_PAYLOAD,
    }
    data = {
        'EvilSite': {
            'username': 'victimtarget',
            'parsing_enabled': True,
            'url_main': 'https://evil.example/',
            'url_user': 'https://evil.example/victimtarget',
            'status': result,
            'http_status': 200,
            'is_similar': False,
            'rank': 1,
            'site': MaigretSite('EvilSite', {}),
            'found': True,
            'ids_data': result.ids_data,
        },
    }
    return [('victimtarget', 'username', data)]


def _assert_no_xss(rendered: str):
    # no executable payload markup survives, only escaped (harmless) text
    assert XSS_NAME_PAYLOAD not in rendered
    assert '<img src=x onerror' not in rendered
    assert '<script>alert(1)</script>' not in rendered
    assert 'onerror="alert(1)"' not in rendered  # image attribute breakout
    assert '&lt;img src=x onerror=alert(document.domain)&gt;' in rendered


def test_html_report_escapes_extracted_profile_data():
    context = generate_report_context(_xss_username_results())
    template, _ = generate_report_template(is_pdf=False)
    rendered = template.render(**context)

    _assert_no_xss(rendered)


def test_pdf_report_escapes_extracted_profile_data():
    context = generate_report_context(_xss_username_results())
    template, _ = generate_report_template(is_pdf=True)
    rendered = template.render(**context)

    _assert_no_xss(rendered)


def test_report_preserves_legit_auto_link():
    # A benign extracted link must still render as a real, clickable anchor.
    result = copy.deepcopy(GOOD_RESULT)
    result.ids_data = {"external_url": "https://example.com/profile"}
    data = {
        'Site': {
            'username': 'u',
            'parsing_enabled': True,
            'url_main': 'https://example.com/',
            'url_user': 'https://example.com/u',
            'status': result,
            'http_status': 200,
            'is_similar': False,
            'rank': 1,
            'site': MaigretSite('Site', {}),
            'found': True,
            'ids_data': result.ids_data,
        },
    }
    context = generate_report_context([('u', 'username', data)])
    template, _ = generate_report_template(is_pdf=False)
    rendered = template.render(**context)

    assert (
        '<a class="auto-link" href="https://example.com/profile">'
        'https://example.com/profile</a>'
    ) in rendered


def test_html_report_broken():
    report_name = 'report_test_broken.html'
    BROKEN_DATA = copy.deepcopy(TEST)
    BROKEN_DATA[0][2]['500px']['status'] = None

    context = generate_report_context(BROKEN_DATA)
    save_html_report(report_name, context)

    report_text = open(report_name).read()

    assert SUPPOSED_BROKEN_BRIEF in report_text
    assert SUPPOSED_BROKEN_GEO in report_text
    assert SUPPOSED_BROKEN_INTERESTS in report_text


@pytest.mark.skip(reason='connection reset, fixme')
def test_pdf_report():
    report_name = 'report_test.pdf'
    context = generate_report_context(TEST)
    save_pdf_report(report_name, context)

    assert os.path.exists(report_name)


def test_save_pdf_report_raises_helpful_error_without_xhtml2pdf(
    monkeypatch, tmp_path
):
    # Setting an entry to None makes a subsequent `import` raise ImportError —
    # this simulates the optional 'pdf' extra not being installed without
    # actually uninstalling xhtml2pdf from the test environment.
    monkeypatch.setitem(sys.modules, 'xhtml2pdf', None)
    monkeypatch.setitem(sys.modules, 'xhtml2pdf.pisa', None)

    context = generate_report_context(TEST)
    target = tmp_path / "report.pdf"

    with pytest.raises(RuntimeError) as excinfo:
        save_pdf_report(str(target), context)

    msg = str(excinfo.value)
    assert "maigret[pdf]" in msg
    assert "pip install" in msg
    assert not target.exists()


def test_xhtml2pdf_is_not_module_level_dependency():
    # Guard against a regression where someone hoists `import xhtml2pdf` /
    # `from xhtml2pdf import pisa` to the top of maigret/report.py — that
    # would force every Maigret user to install the optional extra.
    import maigret.report as report_module

    module_globals = vars(report_module)
    assert 'xhtml2pdf' not in module_globals
    assert 'pisa' not in module_globals


# Report images come from scraped profile data and are attacker-influenced;
# xhtml2pdf resolves <img src> while rendering the PDF, so an intranet URL is a
# request from the host, and a src with no scheme is opened as a local file.
def test_is_safe_report_image_url_rejects_dangerous():
    bad = [
        "file:///etc/passwd",
        "file://C:/Windows/win.ini",
        "data:text/html,<script>",
        "ftp://example.com/x.png",
        "http://127.0.0.1/a.png",
        "http://localhost/a.png",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/a.png",
        "http://192.168.1.1/a.png",
        "http://172.16.0.1/a.png",
        "http://[::1]/a.png",
        "http://0.0.0.0/a.png",
        "//example.com/a.png",  # scheme-relative, no scheme
        # No scheme at all: xhtml2pdf treats these as local paths and opens them.
        "/etc/passwd",
        "C:/Windows/win.ini",
        "../../../../etc/shadow",
        "",
        None,
        42,
    ]
    for value in bad:
        assert _is_safe_report_image_url(value) is False, value


def test_is_safe_report_image_url_rejects_non_global_ranges():
    # Ranges that the private/loopback/link-local flags alone do not catch.
    bad = [
        # CGNAT / shared address space, common inside cloud and k8s networks.
        "http://100.64.0.1/a.png",
        "http://100.127.255.254/a.png",
        # Multicast and reserved are still is_global on CPython, so a bare
        # `return ip.is_global` would let these through.
        "http://224.0.0.1/a.png",
        "http://239.255.255.250/a.png",
        "http://[ff02::1]/a.png",
        # NAT64 well-known prefix: reaches 10.0.0.1 through a NAT64 gateway.
        "http://[64:ff9b::a00:1]/a.png",
        # IPv4-mapped IPv6 forms of blocked v4 addresses.
        "http://[::ffff:127.0.0.1]/a.png",
        "http://[::ffff:169.254.169.254]/a.png",
    ]
    for value in bad:
        assert _is_safe_report_image_url(value) is False, value


def test_is_safe_report_image_url_allows_public_hosts():
    # IP literals resolve without DNS, so this stays offline and deterministic.
    assert _is_safe_report_image_url("https://1.1.1.1/avatar.png") is True
    assert _is_safe_report_image_url("http://8.8.8.8/avatar.png") is True


def test_pdf_link_callback_diverts_unsafe_to_local_blank():
    assert os.path.exists(_BLANK_IMAGE_PATH)
    # Unsafe URLs resolve to a local placeholder path, so xhtml2pdf never
    # fetches or reads them.
    assert _pdf_report_link_callback("file:///etc/passwd", "") == _BLANK_IMAGE_PATH
    assert (
        _pdf_report_link_callback("http://169.254.169.254/x", "") == _BLANK_IMAGE_PATH
    )
    # Safe public URLs pass through unchanged.
    url = "https://1.1.1.1/a.png"
    assert _pdf_report_link_callback(url, "") == url


def test_pdf_report_does_not_fetch_unsafe_image(tmp_path):
    pytest.importorskip("xhtml2pdf")
    import http.server
    import socketserver
    import threading

    hits = []

    class _Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            self.send_response(404)
            self.end_headers()

        def log_message(self, *args):
            pass

    srv = socketserver.TCPServer(("127.0.0.1", 0), _Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        internal = f"http://127.0.0.1:{port}/SSRF-should-not-happen"
        res = MaigretCheckResult(
            "alice",
            "TestSite",
            "http://testsite/alice",
            MaigretCheckStatus.CLAIMED,
            ids_data={"image": internal},
        )
        username_results = [
            (
                "alice",
                "username",
                {"TestSite": {"status": res, "url_user": "http://testsite/alice"}},
            )
        ]
        context = generate_report_context(username_results)
        target = tmp_path / "report.pdf"
        save_pdf_report(str(target), context)
        assert target.exists()
    finally:
        srv.shutdown()

    assert hits == [], f"PDF generation fetched a blocked URL: {hits}"


def test_import_maigret_without_pdf_extras():
    # End-to-end check: spawn a fresh interpreter with every package in the
    # [pdf] extra blocked before any maigret module is loaded, and confirm
    # the package, the report module, and save_pdf_report itself all import
    # cleanly. Mirrors what a user who ran `pip install maigret` (without
    # [pdf]) would experience.
    code = textwrap.dedent(
        """
        import sys
        for name in (
            'xhtml2pdf', 'xhtml2pdf.pisa',
            'arabic_reshaper',
            'bidi', 'bidi.algorithm',
        ):
            sys.modules[name] = None

        import maigret
        import maigret.report
        from maigret.report import save_pdf_report

        assert callable(save_pdf_report)
        print("OK")
        """
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (
        f"stdout={result.stdout!r} stderr={result.stderr!r}"
    )
    assert "OK" in result.stdout


def test_save_graph_report_writes_utf8(tmp_path):
    """The graph HTML must be written with an explicit encoding.

    pyvis inlines the whole vis-network bundle, which carries several hundred
    non-ASCII characters of its own, and its show() opens the target file
    without an encoding argument. That means the locale codepage, so on a
    default Windows install (cp1252) every graph report died with
    UnicodeEncodeError no matter what was scanned. The check runs in a fresh
    interpreter under -X warn_default_encoding so a return to the implicit
    locale encoding fails here too, not only on a non-utf-8 machine.
    """
    target = tmp_path / "report_graph.html"
    probe = tmp_path / "graph_probe.py"
    code = textwrap.dedent(
        f"""
        from maigret.report import save_graph_report
        from maigret.result import MaigretCheckResult, MaigretCheckStatus
        from maigret.sites import MaigretDatabase

        status = MaigretCheckResult(
            'алекс',
            'GitHub',
            'https://github.com/алекс',
            MaigretCheckStatus.CLAIMED,
        )
        results = [
            (
                'алекс',
                'username',
                {{
                    'GitHub': {{
                        'status': status,
                        'url_user': 'https://github.com/алекс',
                    }}
                }},
            )
        ]

        save_graph_report({str(target)!r}, results, MaigretDatabase())
        print("OK")
        """
    )
    probe.write_text(code, encoding="utf-8")

    result = subprocess.run(
        [
            sys.executable,
            "-X",
            "warn_default_encoding",
            "-W",
            "error::EncodingWarning",
            str(probe),
        ],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )
    assert result.returncode == 0, (
        f"stdout={result.stdout!r} stderr={result.stderr!r}"
    )
    assert "OK" in result.stdout

    html = target.read_bytes().decode("utf-8")
    assert '<meta charset="utf-8">' in html
    # the inlined bundle is what used to blow up: it carries non-ASCII of its
    # own, and it has to survive the round trip
    assert "\u00a9" in html
    # the scanned username reaches the graph too (pyvis escapes it into the
    # embedded JSON, hence the \uXXXX form)
    assert r"username: \u0430\u043b\u0435\u043a\u0441" in html


def test_text_report():
    context = generate_report_context(TEST)
    report_text = get_plaintext_report(context)

    for brief_part in SUPPOSED_BRIEF.split():
        assert brief_part in report_text
    assert 'us' in report_text
    assert 'photo' in report_text


def test_text_report_broken():
    BROKEN_DATA = copy.deepcopy(TEST)
    BROKEN_DATA[0][2]['500px']['status'] = None

    context = generate_report_context(BROKEN_DATA)
    report_text = get_plaintext_report(context)

    for brief_part in SUPPOSED_BROKEN_BRIEF.split():
        assert brief_part in report_text
    assert 'us' in report_text
    assert 'photo' in report_text


def test_filter_supposed_data():
    data = {
        'fullname': ['Alice'],
        'gender': ['female'],
        'location': ['Berlin'],
        'age': ['30'],
        'email': ['x@y.z'],  # not allowed, must be dropped
        'bio': ['hi'],  # not allowed
    }
    result = filter_supposed_data(data)
    assert result == {
        'Fullname': 'Alice',
        'Gender': 'female',
        'Location': 'Berlin',
        'Age': '30',
    }


def test_filter_supposed_data_empty():
    assert filter_supposed_data({}) == {}
    assert filter_supposed_data({'nope': ['v']}) == {}


def test_filter_supposed_data_scalar_values():
    # Strings and scalars must be kept whole — previously v[0] on "Alice"
    # silently returned "A" instead of "Alice".
    data = {
        'fullname': 'Alice',
        'gender': 'female',
        'location': 'Berlin',
        'age': 30,
    }
    assert filter_supposed_data(data) == {
        'Fullname': 'Alice',
        'Gender': 'female',
        'Location': 'Berlin',
        'Age': 30,
    }


def test_filter_supposed_data_empty_list_is_dropped():
    # Edge case: list value present but empty should not crash with IndexError,
    # and carries no information, so it is left out of the report.
    assert filter_supposed_data({'fullname': []}) == {}


def test_filter_supposed_data_mixed_values():
    # List and scalar mixed in the same payload.
    data = {'fullname': ['Alice', 'Alicia'], 'gender': 'female'}
    assert filter_supposed_data(data) == {
        'Fullname': 'Alice',
        'Gender': 'female',
    }


def test_sort_report_by_data_points():
    status_many = MaigretCheckResult('', '', '', MaigretCheckStatus.CLAIMED)
    status_many.ids_data = {'a': 1, 'b': 2, 'c': 3}
    status_one = MaigretCheckResult('', '', '', MaigretCheckStatus.CLAIMED)
    status_one.ids_data = {'a': 1}
    status_none = MaigretCheckResult('', '', '', MaigretCheckStatus.CLAIMED)

    results = {
        'few': {'status': status_one},
        'many': {'status': status_many},
        'zero': {'status': status_none},
        'nostatus': {},
    }
    sorted_out = sort_report_by_data_points(results)
    keys = list(sorted_out.keys())
    # site with 3 ids_data fields must come first
    assert keys[0] == 'many'
    # site with 1 field next
    assert keys[1] == 'few'


def test_md_format_value_list():
    assert _md_format_value(['a', 'b', 'c']) == 'a, b, c'


def test_md_format_value_list_with_double_quotes():
    # the YouTube extractor stores its links as JSON
    assert _md_format_value('["https://a.example", "https://b.example"]') == (
        "[https://a.example](https://a.example), [https://b.example](https://b.example)"
    )


def test_md_format_value_url():
    assert _md_format_value('https://example.com') == '[https://example.com](https://example.com)'
    assert _md_format_value('http://x.y') == '[http://x.y](http://x.y)'


def test_md_format_value_keeps_untrusted_value_on_one_line():
    assert _md_format_value('a\n\n# Heading') == 'a # Heading'
    out = _md_format_value('https://x.y/a\n# H')
    assert '\n' not in out
    assert out == '[https://x.y/a # H](https://x.y/a%20#%20H)'


def test_md_format_value_link_destination_cannot_end_early():
    out = _md_format_value('https://a.com/x) [Click](https://evil.example/p')
    # one link: text escaped, destination has no raw ")" "(" "[" "]" or space
    dest = out[out.rindex('](') + 2:-1]
    assert out.startswith('[') and out.endswith(')')
    assert not any(c in dest for c in ' ()[]<>')
    assert '\\[Click\\]' in out
    assert _md_format_value('https://a.com/x]y') == '[https://a.com/x\\]y](https://a.com/x%5Dy)'


def test_md_format_value_benign_parentheses_link_still_links():
    assert _md_format_value('https://en.wikipedia.org/wiki/Foo_(bar)') == (
        '[https://en.wikipedia.org/wiki/Foo_(bar)]'
        '(https://en.wikipedia.org/wiki/Foo_%28bar%29)'
    )


def test_md_format_value_escapes_markup_in_text_and_lists():
    assert _md_format_value(['a', '[b](c)']) == 'a, \\[b\\](c)'
    assert _md_format_value('![i](https://e.x/i.png)') == '!\\[i\\](https://e.x/i.png)'
    assert _md_format_value('`code` \\ x') == '\\`code\\` \\\\ x'
    assert _md_format_value('<https://e.x>') == '\\<https://e.x>'


def test_md_format_value_plain():
    assert _md_format_value('hello') == 'hello'
    assert _md_format_value(42) == '42'


def test_save_csv_report():
    filename = 'report_test.csv'
    save_csv_report(filename, 'test', EXAMPLE_RESULTS)
    with open(filename) as f:
        content = f.read()
    assert 'username,name,url_main' in content
    assert 'test,GitHub' in content


def test_save_txt_report():
    filename = 'report_test.txt'
    save_txt_report(filename, 'test', EXAMPLE_RESULTS)
    with open(filename) as f:
        content = f.read()
    assert 'https://www.github.com/test' in content
    assert 'Total Websites Username Detected On : 1' in content


def test_save_json_report_simple():
    filename = 'report_test.json'
    save_json_report(filename, 'test', EXAMPLE_RESULTS, 'simple')
    with open(filename) as f:
        data = json.load(f)
    assert 'GitHub' in data


def test_save_json_report_ndjson():
    filename = 'report_test_ndjson.json'
    save_json_report(filename, 'test', EXAMPLE_RESULTS, 'ndjson')
    with open(filename) as f:
        lines = f.readlines()
    assert len(lines) == 1
    assert json.loads(lines[0])['sitename'] == 'GitHub'


def _markdown_context_with_rich_ids():
    """Build a context with found accounts, ids_data (incl. image, url, list) to exercise all branches."""
    found_result = copy.deepcopy(GOOD_RESULT)
    found_result.tags = ['photo', 'us']
    found_result.ids_data = {
        "fullname": "Alice",
        "name": "Alice A.",
        "location": "Berlin",
        "bio": "Photographer",
        "external_url": "https://example.com/profile",
        "image": "https://example.com/avatar.png",  # must be skipped
        "aliases": ["alice", "alicea"],  # list value
        "last_online": "2024-01-02 10:00:00",
    }
    data = {
        'Github': {
            'username': 'alice',
            'parsing_enabled': True,
            'url_main': 'https://github.com/',
            'url_user': 'https://github.com/alice',
            'status': found_result,
            'http_status': 200,
            'is_similar': False,
            'rank': 1,
            'site': MaigretSite('Github', {}),
            'found': True,
            'ids_data': found_result.ids_data,
        },
        'Similar': {
            'username': 'alice',
            'url_user': 'https://other.com/alice',
            'is_similar': True,
            'found': True,
            'status': copy.deepcopy(GOOD_RESULT),
        },
    }
    return {
        'username': 'alice',
        'generated_at': '2024-01-02 10:00',
        'brief': 'Search returned 1 account',
        'countries_tuple_list': [('us', 1)],
        'interests_tuple_list': [('photo', 1)],
        'first_seen': '2023-01-01',
        'results': [('alice', 'username', data)],
    }


def test_save_markdown_report():
    filename = 'report_test.md'
    context = _markdown_context_with_rich_ids()
    save_markdown_report(filename, context, run_info={'sites_count': 100, 'flags': '--top-sites 100'})
    with open(filename) as f:
        content = f.read()
    assert '# Report by searching on username "alice"' in content
    assert '## Summary' in content
    assert '## Accounts found' in content
    assert '### Github' in content
    assert '[https://github.com/alice](https://github.com/alice)' in content
    assert 'Ethical use' in content
    assert '100 sites checked' in content
    # image field must NOT appear in per-site listing
    assert 'avatar.png' not in content
    # list field rendered with join
    assert 'alice, alicea' in content
    # external url formatted as markdown link
    assert '[https://example.com/profile](https://example.com/profile)' in content


def test_markdown_summary_escapes_untrusted_profile_values():
    context = _markdown_context_with_rich_ids()
    ids_data = context['results'][0][2]['Github']['ids_data']
    ids_data['fullname'] = 'Alice [x](https://evil.example)'
    ids_data['location'] = 'Berlin\n## Injected heading'
    ids_data['bio'] = 'line one\n\n# Fake section\n`code`'
    ids_data['last_online'] = '2024-01-02\n- injected'

    out = generate_markdown_report(context)
    summary = out[out.index('## Summary'):out.index('## Accounts found')]

    assert '- Fullname: Alice \\[x\\](https://evil.example)' in summary
    assert '- Location: Berlin ## Injected heading' in summary
    assert '- Bio: line one # Fake section \\`code\\`' in summary
    assert '**Last seen:** 2024-01-02 - injected' in summary
    for line in summary.splitlines():
        assert not line.startswith(('#', '## Injected', '- injected')) or line == '## Summary'


def test_markdown_account_url_keeps_link_intact_for_special_characters():
    context = _markdown_context_with_rich_ids()
    site = context['results'][0][2]['Github']
    site['url_user'] = 'https://example.com/u/alice(1) b'

    out = generate_markdown_report(context)

    assert '- **URL:** [https://example.com/u/alice(1) b](https://example.com/u/alice%281%29%20b)' in out


def test_markdown_account_tags_are_escaped():
    context = _markdown_context_with_rich_ids()
    context['results'][0][2]['Github']['status'].tags = ['photo', 'x`y']

    out = generate_markdown_report(context)

    assert '- **Tags:** photo, x\\`y' in out


def test_markdown_last_seen_compares_dates_not_strings():
    context = _markdown_context_with_rich_ids()
    data = context['results'][0][2]
    data['Github']['ids_data']['last_online'] = 'Mon, 01 Jan 2024 10:00:00'
    data['Gitlab'] = dict(
        data['Github'], ids_data={'updated_at': '2024-05-01 10:00:00'}
    )

    out = generate_markdown_report(context)

    assert '**Last seen:** 2024-05-01 10:00:00' in out


def test_markdown_last_seen_reads_naive_dates_as_utc():
    context = _markdown_context_with_rich_ids()
    data = context['results'][0][2]
    data['Github']['ids_data']['last_online'] = '2024-01-01T10:00:00Z'
    data['Gitlab'] = dict(
        data['Github'], ids_data={'last_online': '2025-06-01 10:00'}
    )

    out = generate_markdown_report(context)

    assert '**Last seen:** 2025-06-01 10:00' in out


def test_save_markdown_report_minimal_context():
    """No run_info, no first_seen — exercise the fallback branches."""
    filename = 'report_test_min.md'
    context = {
        'username': 'bob',
        'brief': 'nothing found',
        'results': [],
    }
    save_markdown_report(filename, context)
    with open(filename) as f:
        content = f.read()
    assert '# Report by searching on username "bob"' in content
    assert '## Summary' in content


def test_get_plaintext_report_minimal():
    """Minimal context without countries/interests."""
    context = {
        'brief': 'Nothing to report.',
        'interests_tuple_list': [],
        'countries_tuple_list': [],
    }
    out = get_plaintext_report(context)
    assert 'Nothing to report.' in out
    assert 'Countries:' not in out
    assert 'Interests' not in out


def _username_results_with_ids(ids, username='alice'):
    return [
        (
            username,
            'username',
            {'Site': {'status': copy.deepcopy(GOOD_RESULT), 'ids_usernames': ids}},
        )
    ]


@pytest.mark.parametrize(
    'found_id, shown',
    [
        ('bob\x1b[2J\x07', 'bob'),
        ('b\u202eob', 'bob'),
        ('bob\r\n[+] Fake', 'bob  [+] Fake'),
        # an unterminated sequence must not swallow what follows the id
        ('bob\x1b]0;title', 'bob'),
        ('\u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u0645', '\u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u0645'),
    ],
)
def test_text_report_ids_are_printable(found_id, shown):
    """The ids come from profile pages, and the text report is printed."""
    ids = {found_id: 'username', '123\x1b[31m': 'vk_id', 'carol': 'username'}
    context = generate_report_context(_username_results_with_ids(ids))

    assert get_plaintext_report(context).splitlines() == [
        'Search by username alice returned 1 accounts.',
        f"Found target's other IDs: {shown}, 123 (vk_id), carol.",
        'Extended info extracted from 0 accounts.',
    ]


@pytest.mark.parametrize(
    'ids, found',
    [
        ({'\x1b[2J': 'vk_id', '_': 'username'}, ["Found target's other IDs: _."]),
        ({'\x1b[2J': 'vk_id', '\x07\n': 'gaia_id'}, []),
        ({'\u200c': 'username', '\u200d \u200c': 'vk_id'}, []),
    ],
)
def test_text_report_skips_ids_without_printable_text(ids, found):
    context = generate_report_context(_username_results_with_ids(ids))

    assert get_plaintext_report(context).splitlines() == [
        'Search by username alice returned 1 accounts.',
        *found,
        'Extended info extracted from 0 accounts.',
    ]


def test_text_report_searched_username_is_printable():
    """An id found on a page is searched next, so it gets a line of its own."""
    context = generate_report_context(
        _username_results_with_ids({}, username='bob\x1b]0;title')
    )

    assert get_plaintext_report(context).splitlines()[0] == (
        'Search by username bob returned 1 accounts.'
    )
    assert context['username'] == 'bob\x1b]0;title'


def _username_results_with_created_at(*created_ats):
    results = {}
    for i, created_at in enumerate(created_ats):
        result = copy.deepcopy(GOOD_RESULT)
        result.ids_data = {"created_at": created_at}
        results[f'Site{i}'] = {
            'username': 'alice',
            'parsing_enabled': True,
            'url_main': f'https://site{i}.example/',
            'url_user': f'https://site{i}.example/alice',
            'status': result,
            'http_status': 200,
            'is_similar': False,
            'rank': 1,
            'site': MaigretSite(f'Site{i}', {}),
            'found': True,
            'ids_data': result.ids_data,
        }
    return [('alice', 'username', results)]


def test_report_context_first_seen_picks_earliest_parseable_date():
    context = generate_report_context(
        _username_results_with_created_at('2021-03-03', 'garbage', '2019-05-05')
    )
    assert context['first_seen'] == '2019-05-05'


def test_report_context_first_seen_ignores_unparseable_first_value():
    """An unparseable first created_at must not poison every later comparison."""
    context = generate_report_context(
        _username_results_with_created_at('garbage', '2020-01-01', '2019-05-05')
    )
    assert context['first_seen'] == '2019-05-05'
def test_save_pdf_report_keeps_previous_file_when_rendering_fails(tmp_path):
    pytest.importorskip('xhtml2pdf')
    from unittest import mock
    from xhtml2pdf import pisa

    target = tmp_path / 'report.pdf'
    target.write_bytes(b'previous report')
    context = {
        'username': 'alice',
        'brief': 'b',
        'results': [],
        'first_seen': None,
        'interests_tuple_list': [],
        'countries_tuple_list': [],
        'supposed_data': {},
        'generated_at': '2024-01-02 10:00',
    }

    with mock.patch.object(pisa, 'pisaDocument', side_effect=RuntimeError('boom')):
        with pytest.raises(RuntimeError):
            save_pdf_report(str(target), context)

    assert target.read_bytes() == b'previous report'
def test_report_context_first_seen_compares_naive_and_aware_dates():
    """A date with a timezone and one without must still be ordered, in any order."""
    for dates in (
        ('2021-03-02', '2020-01-01T00:00:00Z'),
        ('2020-01-01T00:00:00Z', '2021-03-02'),
    ):
        context = generate_report_context(_username_results_with_created_at(*dates))
        assert context['first_seen'] == '2020-01-01T00:00:00Z', dates


def test_graph_skips_usernames_without_claimed_accounts(default_db):
    """A username with zero hits must not become a node.

    Searching several usernames (or using --permute) brings in variants that
    claim nothing; the graph used to give each of them a node with no edges.
    """
    from maigret.report import _build_maigret_graph

    empty_username = (
        'nobodyhere12345',
        'username',
        {
            'GitHub': {
                'username': 'nobodyhere12345',
                'url_main': 'https://github.com/',
                'url_user': 'https://github.com/nobodyhere12345',
                'status': BAD_RESULT,
                'http_status': 404,
                'is_similar': False,
            },
        },
    )

    graph = _build_maigret_graph([empty_username], default_db)

    assert 'nobodyhere12345' not in str(
        list(graph.nodes(data=True))
    ), 'username with no claimed accounts still got a node'


def test_graph_keeps_usernames_with_claimed_accounts(default_db):
    """The fix must not drop usernames that do have hits."""
    from maigret.report import _build_maigret_graph

    graph = _build_maigret_graph(TEST, default_db)

    assert 'alexaimephotographycars' in str(
        list(graph.nodes(data=True))
    ), 'a username with claimed accounts disappeared from the graph'


def test_build_maigret_graph_keeps_going_on_an_unhashable_value():
    """ast.literal_eval raises TypeError for a repr holding an unhashable value
    inside a set; the field is kept as the text it is instead of ending the
    graph."""
    from maigret.report import _build_maigret_graph
    from maigret.result import MaigretCheckResult, MaigretCheckStatus
    from maigret.sites import MaigretDatabase

    status = MaigretCheckResult(
        'alice',
        'Site',
        'https://s/alice',
        MaigretCheckStatus.CLAIMED,
        ids_data={'profile': '[{[1]}]', 'name': 'Alice'},
    )
    results = [('alice', 'username', {'Site': {'status': status, 'url_user': 'https://s/alice'}})]
    graph = _build_maigret_graph(results, MaigretDatabase())
    assert 'profile: [{[1]}]' in graph.nodes
    assert 'name: alice' in graph.nodes, 'the fields after the bad one are still read'
def test_save_xmind_report_explains_missing_xmind_package(tmp_path, monkeypatch):
    """XMind is optional: a missing package gives a clear error, not an import crash."""
    monkeypatch.setattr('maigret.report.xmind', None)
    with pytest.raises(RuntimeError, match="XMind"):
        save_xmind_report(str(tmp_path / 'r.xmind'), 'u', {})



def test_markdown_serialized_list_value_becomes_links():
    context = _markdown_context_with_rich_ids()
    ids = context['results'][0][2]['Github']['ids_data']
    ids['links'] = "['https://a.example/x', 'https://b.example/y']"

    out = generate_markdown_report(context)

    assert (
        '- Links: [https://a.example/x](https://a.example/x), '
        '[https://b.example/y](https://b.example/y)'
    ) in out

def test_markdown_unparseable_list_text_stays_one_escaped_value():
    context = _markdown_context_with_rich_ids()
    ids = context['results'][0][2]['Github']['ids_data']
    ids['links'] = "['https://a.example/x', "

    out = generate_markdown_report(context)

    assert "- Links: \\['https://a.example/x'," in out

def test_markdown_username_cannot_break_heading_or_code_span():
    context = _markdown_context_with_rich_ids()
    context['username'] = 'al`ice\n## Injected'

    out = generate_markdown_report(context)

    assert '# Report by searching on username "al\\`ice ## Injected"' in out
    assert 'matching the username ``al`ice ## Injected``.' in out
    assert not any(line.startswith('## Injected') for line in out.splitlines())

def test_markdown_site_heading_is_single_escaped_line():
    context = _markdown_context_with_rich_ids()
    data = context['results'][0][2]
    data['Gi[t]\nhub'] = data.pop('Github')

    out = generate_markdown_report(context)

    assert '### Gi\\[t\\] hub' in out

def test_md_format_value_unhashable_repr_does_not_raise():
    """A repr holding an unhashable value inside a set raises TypeError from the
    literal parse; the value is shown as the text it is instead."""
    assert _md_format_value("['a', {['x']}]") == r"\['a', {​\['x'\]}\]".replace("\u200b", "")
def _context_with_ids(ids_data):
    results = _username_results_with_created_at(None)
    for v in results[0][2].values():
        v['status'].ids_data = ids_data
        v['ids_data'] = ids_data
    return generate_report_context(results)


def test_reports_skip_socid_internal_fields():
    """socid_extractor names the scheme it used in _extractor."""
    context = _context_with_ids({'fullname': 'Jo Example', '_extractor': 'phpBB'})

    pages = [generate_markdown_report(context)]
    for is_pdf in (False, True):
        template, css = generate_report_template(is_pdf=is_pdf)
        pages.append(template.render(css=css, **context))

    for page in pages:
        assert 'Jo Example' in page
        assert 'xtractor' not in page
        assert 'phpBB' not in page


@pytest.mark.parametrize('is_pdf', [False, True])
def test_html_and_pdf_reports_show_socid_list_strings_as_lists(is_pdf):
    """socid_extractor returns a list as its repr."""
    context = _context_with_ids({
        'forums': "['Forum 1-3', 'News']",
        'bio': '[not a list',
        'about': "['a', {['x']}]",  # literal_eval raises TypeError
    })
    template, css = generate_report_template(is_pdf=is_pdf)
    page = template.render(css=css, **context)

    assert 'Forum 1-3, News' in page
    assert "['Forum" not in page and '[&#39;Forum' not in page
    assert '[not a list' in page
    assert str(escape("['a', {['x']}]")) in page
