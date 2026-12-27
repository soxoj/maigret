import ast
import csv
import html
import io
import ipaddress
import json
import logging
import os
import re
import socket
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from typing import Dict, Any, Optional
from urllib.parse import urlparse
from xml.etree import ElementTree

try:
    import xmind  # type: ignore[import-untyped]
except ImportError:  # optional: only the XMind report needs it
    xmind = None
from dateutil.tz import gettz
from dateutil.parser import parse as parse_datetime_str
from jinja2 import Template

from .checking import SUPPORTED_IDS
from .result import MaigretCheckStatus
from .sites import MaigretDatabase
from .utils import is_country_tag, CaseConverter, enrich_link_str, ascii_data_display


ADDITIONAL_TZINFO = {"CDT": gettz("America/Chicago")}


def _parse_report_datetime(value):
    """Parse a report timestamp into an aware datetime.

    Values without a timezone are read as UTC so that they compare with
    offset-aware values instead of raising TypeError. A value with no date
    in it, such as a bare time ("10:30"), is rejected: dateutil would fill
    in today's date and make it look like the newest timestamp. A value
    without a year, such as "5 May", parses in year 1 and would look like
    the oldest timestamp, so it is rejected too.
    """
    dt = parse_datetime_str(
        str(value), default=datetime(1, 1, 1), tzinfos=ADDITIONAL_TZINFO
    )
    if dt.year == 1:
        raise ValueError(f"No date in timestamp: {value!r}")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


SUPPORTED_JSON_REPORT_FORMATS = [
    "simple",
    "ndjson",
]

"""
UTILS
"""


def _is_blank(value) -> bool:
    return value is None or (
        isinstance(value, (str, list, tuple, dict, set)) and not value
    )


def _as_list(value):
    """A list socid_extractor returned as its repr ("['a', 'b']") becomes a list.

    socid_extractor stringifies every field, so a list arrives as Python list
    syntax; reports would print the brackets and quotes. Anything else, a
    bracketed string that is not a list literal included, is returned as is.
    """
    if isinstance(value, str) and value.strip().startswith("["):
        parsed = ascii_data_display(value.strip())
        if isinstance(parsed, list):
            return parsed
    return value


def _is_internal_field(name) -> bool:
    """socid_extractor's own bookkeeping, e.g. "_extractor" (the scheme name)."""
    return isinstance(name, str) and name.startswith("_")


def filter_supposed_data(data):
    allowed_fields = ["fullname", "gender", "location", "age"]

    def _first(v):
        if isinstance(v, (list, tuple)):
            for item in v:
                if not _is_blank(item):
                    return item
            return None
        return v

    result = {}
    for k, v in data.items():
        if k not in allowed_fields:
            continue
        value = _first(v)
        # Fields the site returned empty carry no information; "Gender: None"
        # and a bare "Location:" only add noise to the report.
        if not _is_blank(value):
            result[CaseConverter.snake_to_title(k)] = value
    return result


def sort_report_by_data_points(results):
    return dict(
        sorted(
            results.items(),
            key=lambda x: len(
                (x[1].get('status') and x[1]['status'].ids_data or {}).keys()
            ),
            reverse=True,
        )
    )


"""
REPORTS SAVING
"""


def save_csv_report(filename: str, username: str, results: dict):
    with open(filename, "w", newline="", encoding="utf-8") as f:
        generate_csv_report(username, results, f)


def save_txt_report(filename: str, username: str, results: dict):
    with open(filename, "w", encoding="utf-8") as f:
        generate_txt_report(username, results, f)


def save_html_report(filename: str, context: dict):
    template, _ = generate_report_template(is_pdf=False)
    filled_template = template.render(**context)
    with open(filename, "w", encoding="utf-8") as f:
        f.write(filled_template)


PDF_EXTRA_HINT = (
    "PDF reports require the optional 'pdf' extra. "
    "Install it with: pip install 'maigret[pdf]'"
)


class PdfSupportUnavailable(RuntimeError):
    """The optional PDF dependencies could not be imported."""


# 1x1 transparent PNG substituted for any report image URL that isn't a safe
# public http(s) resource (see _is_safe_report_image_url).
_BLANK_IMAGE_PATH = os.path.join(
    os.path.dirname(os.path.realpath(__file__)), "resources", "blank.png"
)


def _is_safe_report_image_url(uri) -> bool:
    """Whether ``uri`` is a public http(s) image safe to fetch during PDF render.

    Report images come from scraped profile data (``ids_data['image']``), which
    is attacker-influenced. xhtml2pdf resolves ``<img src>`` while building the
    PDF, so an intranet or cloud-metadata URL is a request made by the machine
    running maigret (server-side in the web UI). A src with no scheme at all is
    worse than a URL: xhtml2pdf falls back to treating it as a local path and
    opens it. Only allow http(s) hosts that resolve to public addresses.
    """
    if not isinstance(uri, str):
        return False
    parsed = urlparse(uri.strip())
    if parsed.scheme not in ("http", "https"):
        return False
    host = parsed.hostname
    if not host:
        return False
    try:
        infos = socket.getaddrinfo(host, None)
    except (socket.gaierror, UnicodeError, ValueError):
        return False
    if not infos:
        return False
    for info in infos:
        try:
            ip = ipaddress.ip_address(info[4][0])
        except ValueError:
            return False
        mapped = getattr(ip, "ipv4_mapped", None)
        if mapped is not None:
            ip = mapped
        # is_global is False for private, loopback, link-local, unspecified and
        # CGNAT (100.64.0.0/10) addresses. Multicast and reserved ranges are
        # still is_global on CPython, so they stay explicit: 64:ff9b::/96 is
        # reserved but routes to IPv4 through a NAT64 gateway.
        if not ip.is_global or ip.is_multicast or ip.is_reserved:
            return False
    return True


def _pdf_report_link_callback(uri, rel):
    """xhtml2pdf resource resolver: let safe public images through, and divert
    everything else to a local blank placeholder so no fetch/read happens.

    Returning a local path (rather than raising) keeps report generation working
    even when a scanned profile carries a hostile image URL — a raise would abort
    the whole PDF.
    """
    if _is_safe_report_image_url(uri):
        return uri
    return _BLANK_IMAGE_PATH


def _pdf_blank_image_callback(uri, rel):
    """Never download a picture: a direct request would bypass the proxy."""
    return _BLANK_IMAGE_PATH


def save_pdf_report(filename: str, context: dict, proxy: Optional[str] = None):
    # Imported lazily so that users without the optional 'pdf' extra
    # can still import maigret.report and use other report formats.
    try:
        from xhtml2pdf import pisa  # type: ignore[import-untyped]
    except ImportError as e:
        raise PdfSupportUnavailable(PDF_EXTRA_HINT) from e

    template, css = generate_report_template(is_pdf=True)
    filled_template = template.render(**context)

    # Render in memory first: opening the target before rendering would
    # truncate an existing report when rendering fails.
    buffer = io.BytesIO()
    pisa.pisaDocument(
        io.StringIO(filled_template),
        dest=buffer,
        default_css=css,
        link_callback=(
            _pdf_blank_image_callback if proxy else _pdf_report_link_callback
        ),
    )

    with open(filename, "wb") as f:
        f.write(buffer.getvalue())


def save_json_report(filename: str, username: str, results: dict, report_type: str):
    with open(filename, "w", encoding="utf-8") as f:
        generate_json_report(username, results, f, report_type=report_type)


GRAPH_VISUAL_OPTIONS = {
    'interaction': {
        'hover': True,
        'navigationButtons': True,
        'keyboard': {'enabled': True},
    },
    'nodes': {
        'borderWidth': 2,
        'font': {'color': '#e2e8f0', 'face': 'Arial', 'size': 14},
    },
    'edges': {
        'color': {
            'color': '#64748b',
            'highlight': '#f8fafc',
            'hover': '#cbd5e1',
            'inherit': False,
        },
        'smooth': False,
    },
    'groups': {
        'identity': {
            'color': {'background': '#7c3aed', 'border': '#c4b5fd'},
        },
        'account': {
            'color': {'background': '#d97706', 'border': '#fcd34d'},
        },
        'site': {
            'color': {'background': '#059669', 'border': '#6ee7b7'},
        },
        'metadata': {
            'color': {'background': '#2563eb', 'border': '#93c5fd'},
        },
    },
    'physics': {
        'stabilization': {
            'enabled': True,
            'iterations': 200,
            'updateInterval': 25,
            'fit': True,
        },
    },
}


class MaigretGraph:
    max_label_length = 48
    other_params: dict = {'size': 10, 'group': 'metadata'}
    site_params: dict = {'size': 15, 'group': 'site'}
    account_params: dict = {'size': 15, 'group': 'account'}
    username_params: dict = {'size': 20, 'group': 'identity'}

    def __init__(self, graph):
        self.G = graph

    def add_node(self, key, value):
        value_text = str(value)
        node_name = f'{key}: {value_text}'

        params = dict(self.other_params)
        if key in SUPPORTED_IDS:
            params = dict(self.username_params)
        elif key == 'site':
            params = dict(self.site_params)
        elif key == 'account':
            params = dict(self.account_params)

        params['label'] = (
            node_name
            if len(node_name) <= self.max_label_length
            else f'{node_name[: self.max_label_length - 3]}...'
        )
        params['title'] = f'<b>{html.escape(str(key))}</b><br>{html.escape(value_text)}'

        self.G.add_node(node_name, **params)
        return node_name

    def link(self, node1_name, node2_name, title):
        self.G.add_edge(node1_name, node2_name, weight=2, title=title)


def _build_maigret_graph(username_results: list, db: MaigretDatabase):
    import networkx as nx

    G: Any = nx.Graph()
    graph = MaigretGraph(G)

    base_site_nodes = {}
    site_account_nodes = {}
    processed_values: Dict[str, Any] = {}  # Track processed values to avoid duplicates

    for username, id_type, results in username_results:
        # Add username node, using normalized version directly if different
        norm_username = username.lower()

        # Only create a node for usernames that actually claimed something.
        # A multi-username run (or --permute) easily brings in dozens of
        # variants with zero hits; creating their nodes anyway left the graph
        # full of disconnected dots.
        has_claimed = any(
            d.get('status') is not None
            and not d.get('is_similar')
            and d['status'].status == MaigretCheckStatus.CLAIMED
            for d in results.values()
        )
        if not has_claimed:
            continue

        username_node_name = graph.add_node(id_type, norm_username)

        for website_name, dictionary in results.items():
            if dictionary.get("is_similar"):
                continue

            status = dictionary.get("status")
            if not status or status.status != MaigretCheckStatus.CLAIMED:
                continue

            # base site node
            site_base_url = website_name
            if site_base_url not in base_site_nodes:
                base_site_nodes[site_base_url] = graph.add_node('site', site_base_url)

            site_base_node_name = base_site_nodes[site_base_url]

            # account node
            account_url = dictionary.get('url_user', f'{site_base_url}/{norm_username}')
            account_node_id = f"{site_base_url}: {account_url}"
            if account_node_id not in site_account_nodes:
                site_account_nodes[account_node_id] = graph.add_node(
                    'account', account_url
                )

            account_node_name = site_account_nodes[account_node_id]

            # link username → account → site
            graph.link(username_node_name, account_node_name, 'Matched account')
            graph.link(account_node_name, site_base_node_name, 'Hosted on site')

            def process_ids(parent_node, ids):
                for k, v in ids.items():
                    if (
                        k.endswith('_count')
                        or k.startswith('is_')
                        or k.endswith('_at')
                        or k == 'image'
                        # Shared by every account the same scheme parsed, so
                        # its node would link unrelated people.
                        or _is_internal_field(k)
                    ):
                        continue

                    # Normalize value if string
                    norm_v = v.lower() if isinstance(v, str) else v
                    value_key = f"{k}:{norm_v}"

                    if value_key in processed_values:
                        ids_data_name = processed_values[value_key]
                    else:
                        v_data = v
                        if isinstance(v, str) and v.startswith('['):
                            try:
                                v_data = ast.literal_eval(v)
                            except (
                                ValueError,
                                SyntaxError,
                                MemoryError,
                                RecursionError,
                                TypeError,
                            ):
                                # Text that merely starts with "[" (a bio like
                                # "[dev] ...") is an ordinary value, not a list.
                                # A repr holding an unhashable value inside a set
                                # raises TypeError from the literal parse.
                                v_data = v

                        if isinstance(v_data, list):
                            list_node_name = graph.add_node(k, v_data)
                            processed_values[value_key] = list_node_name
                            for vv in v_data:
                                data_node_name = graph.add_node(k, vv)
                                graph.link(
                                    list_node_name, data_node_name, 'Extracted value'
                                )

                                if isinstance(vv, str):
                                    add_ids = {
                                        a: b
                                        for b, a in db.extract_ids_from_url(vv).items()
                                    }
                                    if add_ids:
                                        process_ids(data_node_name, add_ids)
                            ids_data_name = list_node_name
                        else:
                            ids_data_name = graph.add_node(k, norm_v)
                            processed_values[value_key] = ids_data_name

                            if 'username' in k or k in SUPPORTED_IDS:
                                new_username_key = f"username:{norm_v}"
                                if new_username_key not in processed_values:
                                    new_username_node_name = graph.add_node(
                                        'username', norm_v
                                    )
                                    processed_values[new_username_key] = (
                                        new_username_node_name
                                    )
                                    graph.link(
                                        ids_data_name,
                                        new_username_node_name,
                                        'Derived identifier',
                                    )

                            if isinstance(v, str):
                                add_ids = {
                                    k: v for v, k in db.extract_ids_from_url(v).items()
                                }
                                if add_ids:
                                    process_ids(ids_data_name, add_ids)

                    graph.link(parent_node, ids_data_name, 'Extracted profile data')

            if status.ids_data:
                process_ids(account_node_name, status.ids_data)

    # Keep structural nodes addressable and shorten only their displayed labels.
    # Large extracted values are still omitted to avoid cluttering the graph.
    nodes_to_remove = [
        node
        for node, data in G.nodes(data=True)
        if len(str(node)) > 100
        and data.get('group') == 'metadata'
        and G.degree(node) <= 1
    ]
    G.remove_nodes_from(nodes_to_remove)

    # Remove site nodes with only one connection
    single_degree_sites = [
        n for n, deg in G.degree() if n.startswith("site:") and deg <= 1
    ]
    G.remove_nodes_from(single_degree_sites)

    return G


def save_graph_report(filename: str, username_results: list, db: MaigretDatabase):
    G = _build_maigret_graph(username_results, db)

    # Generate interactive visualization
    from pyvis.network import Network  # type: ignore[import-untyped]

    # cdn_resources="in_line": self-contained HTML, no lib/ folder written
    # relative to the process cwd (pyvis's default "local" mode does that,
    # which breaks when the report is served from a different directory).
    nt = Network(
        notebook=True,
        height="100vh",
        width="100%",
        bgcolor="#0f172a",
        font_color="#e2e8f0",
        cdn_resources="in_line",
    )
    nt.from_nx(G)
    nt.set_options(json.dumps(GRAPH_VISUAL_OPTIONS))
    # Render and write the file here instead of calling nt.show(): pyvis opens
    # the target with open(name, "w+"), i.e. the locale encoding, which on
    # Windows is a non-UTF-8 codepage (cp1252 by default). The inlined
    # vis-network bundle carries several hundred non-ASCII characters of its
    # own, so the write failed with UnicodeEncodeError for every graph report,
    # whatever was scanned. The template already declares a utf-8 charset.
    graph_html = nt.generate_html(name=filename, notebook=True)
    with open(filename, "w", encoding="utf-8") as f:
        f.write(graph_html)


def _graph_to_cypher(G) -> str:
    """Serialize a maigret networkx graph as an idempotent Cypher script.

    Nodes are MERGEd on their unique ``name`` so re-importing the same report
    does not create duplicate nodes; edges become ``[:LINKED_TO]`` relationships.
    """

    def cstr(value) -> str:
        # Cypher single-quoted string literal, with escaping.
        s = (
            str(value)
            .replace('\\', '\\\\')
            .replace("'", "\\'")
            .replace('\n', '\\n')
            .replace('\r', '\\r')
            .replace('\t', '\\t')
        )
        return "'" + s + "'"

    lines = [
        "// maigret Neo4j export. Import: cypher-shell -u neo4j -p <password> < <file>.cypher",
        "CREATE CONSTRAINT maigret_node_name IF NOT EXISTS",
        "FOR (n:MaigretNode) REQUIRE n.name IS UNIQUE;",
        "",
    ]
    for node in G.nodes():
        node_type, _, label = str(node).partition(':')
        lines.append(
            "MERGE (n:MaigretNode {name: %s}) SET n.type = %s, n.label = %s;"
            % (cstr(node), cstr(node_type.strip()), cstr(label.strip()))
        )
    lines.append("")
    for node1, node2 in G.edges():
        lines.append(
            "MATCH (a:MaigretNode {name: %s}), (b:MaigretNode {name: %s}) "
            "MERGE (a)-[:LINKED_TO]->(b);" % (cstr(node1), cstr(node2))
        )
    lines.append("")
    return "\n".join(lines)


def save_neo4j_report(filename: str, username_results: list, db: MaigretDatabase):
    """Save a Neo4j Cypher report of the maigret graph (see ``_graph_to_cypher``).

    Load the resulting file with ``cypher-shell -u neo4j -p <password> < file``
    or paste it into the Neo4j Browser.
    """
    G = _build_maigret_graph(username_results, db)
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(_graph_to_cypher(G))


def get_plaintext_report(context: dict) -> str:
    output = (context['brief'] + " ").replace('. ', '.\n')
    interests = list(map(lambda x: x[0], context.get('interests_tuple_list', [])))
    countries = list(map(lambda x: x[0], context.get('countries_tuple_list', [])))
    if countries:
        output += f'Countries: {", ".join(countries)}\n'
    if interests:
        output += f'Interests (tags): {", ".join(interests)}\n'
    return output.strip()


_MD_TEXT_ESCAPE = re.compile(r"([\\`\[\]<])")
_MD_URL_ENCODE = {
    " ": "%20", "(": "%28", ")": "%29", "[": "%5B", "]": "%5D",
    "<": "%3C", ">": "%3E", "`": "%60", "\\": "%5C",
}


def _md_plain(value) -> str:
    """Collapse line breaks and escape Markdown characters in a short text."""
    return _MD_TEXT_ESCAPE.sub(r"\\\1", " ".join(str(value).split()))


def _md_code(value) -> str:
    """Wrap a text in a code span that a backtick inside it cannot close."""
    text = " ".join(str(value).split())
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * (longest + 1)
    pad = " " if text.startswith("`") or text.endswith("`") else ""
    return f"{fence}{pad}{text}{pad}{fence}"


def _md_format_value(value) -> str:
    """Format a value for Markdown output, detecting links.

    Values come from remote profile pages, so they are untrusted: a line
    break would start a new Markdown block, and brackets, parentheses or
    backticks would change how the rest of the line renders. Links keep
    working, with the characters that end a link destination encoded.
    """
    if isinstance(value, str) and value.startswith("['"):
        # extractors store lists as their repr; show them as a list of links.
        # A repr that holds an unhashable value inside a set raises TypeError
        # from the literal parse; such a value is shown as the text it is.
        try:
            parsed = ascii_data_display(value)
        except TypeError:
            parsed = value
        if isinstance(parsed, list):
            value = parsed
    if isinstance(value, list):
        return ", ".join(_md_format_value(v) for v in value)
    s = " ".join(str(value).split())
    text = _MD_TEXT_ESCAPE.sub(r"\\\1", s)
    if re.match(r"^https?://", s):
        dest = "".join(_MD_URL_ENCODE.get(c, c) for c in s)
        return f"[{text}]({dest})"
    return text


def generate_markdown_report(context: dict, run_info: dict = None) -> str:
    username = context.get("username", "unknown")
    generated_at = context.get("generated_at", "")
    brief = context.get("brief", "")
    countries = context.get("countries_tuple_list", [])
    interests = context.get("interests_tuple_list", [])
    first_seen = context.get("first_seen")
    results = context.get("results", [])

    # Collect ALL values for key fields across all accounts
    all_fields: Dict[str, list] = {}
    last_seen = None
    last_seen_dt = None
    for _, _, data in results:
        for _, v in data.items():
            if not v.get("found") or v.get("is_similar"):
                continue
            ids_data = v.get("ids_data", {})
            # Map multiple source fields to unified output fields
            field_sources = {
                "fullname": ("fullname", "name"),
                "location": ("location", "country", "city", "country_code", "locale", "region"),
                "gender": ("gender",),
                "bio": ("bio", "about", "description"),
            }
            for out_field, source_keys in field_sources.items():
                for src in source_keys:
                    val = ids_data.get(src)
                    if val:
                        all_fields.setdefault(out_field, [])
                        # A list value is several values, not one "['a', 'b']"
                        for item in val if isinstance(val, list) else [val]:
                            val_str = str(item)
                            if not _is_blank(item) and val_str not in all_fields[out_field]:
                                all_fields[out_field].append(val_str)
            # Track last_seen
            for ts_field in ("last_online", "latest_activity_at", "updated_at"):
                ts = ids_data.get(ts_field)
                if not ts:
                    continue
                try:
                    ts_dt = _parse_report_datetime(ts)
                    if last_seen_dt is None or ts_dt > last_seen_dt:
                        last_seen, last_seen_dt = ts, ts_dt
                except Exception:
                    if last_seen_dt is None and (
                        last_seen is None or str(ts) > str(last_seen)
                    ):
                        last_seen = ts

    lines = []
    lines.append(f"# Report by searching on username \"{_md_plain(username)}\"\n")

    # Generated line with run info
    gen_line = f"Generated at {generated_at} by [Maigret](https://github.com/soxoj/maigret)"
    if run_info:
        parts = []
        if run_info.get("sites_count"):
            parts.append(f"{run_info['sites_count']} sites checked")
        if run_info.get("flags"):
            parts.append(f"flags: `{run_info['flags']}`")
        if parts:
            gen_line += f" ({', '.join(parts)})"
    lines.append(f"{gen_line}\n")

    # Summary
    lines.append("## Summary\n")
    lines.append(f"{' '.join(str(brief).split())}\n")

    if all_fields:
        lines.append("**Information extracted from accounts:**\n")
        for field, values in all_fields.items():
            title = CaseConverter.snake_to_title(field)
            lines.append(f"- {title}: {'; '.join(_md_format_value(v) for v in values)}")
        lines.append("")

    if countries:
        geo = ", ".join(f"{code} (x{count})" for code, count in countries)
        lines.append(f"**Country tags:** {geo}\n")

    if interests:
        tags = ", ".join(f"{tag} (x{count})" for tag, count in interests)
        lines.append(f"**Website tags:** {tags}\n")

    if first_seen:
        lines.append(f"**First seen:** {first_seen}")
    if last_seen:
        lines.append(f"**Last seen:** {_md_format_value(last_seen)}")
    if first_seen or last_seen:
        lines.append("")

    # Accounts found
    lines.append("## Accounts found\n")

    for u, id_type, data in results:
        for site_name, v in data.items():
            if not v.get("found") or v.get("is_similar"):
                continue

            lines.append(f"### {_md_plain(site_name)}\n")
            lines.append(f"- **URL:** {_md_format_value(v.get('url_user', ''))}")

            tags = v.get("status") and v["status"].tags or []
            if tags:
                lines.append(f"- **Tags:** {_md_format_value(list(tags))}")
                lines.append("")

            ids_data = v.get("ids_data", {})
            if ids_data:
                for field, value in ids_data.items():
                    if (
                        field == "image"
                        or _is_internal_field(field)
                        or _is_blank(value)
                    ):
                        continue
                    title = CaseConverter.snake_to_title(field)
                    lines.append(f"- {title}: {_md_format_value(value)}")

            lines.append("")

    # Possible false positives
    lines.append("## Possible false positives\n")
    lines.append(
        f"This report was generated by searching for accounts matching the username {_md_code(username)}. "
        f"Accounts listed above may belong to different people who happen to use the same "
        f"or similar username. Results without extracted personal information could contain "
        f"some false positive findings. Always verify findings before drawing conclusions.\n"
    )

    # Ethical use
    lines.append("## Ethical use\n")
    lines.append(
        "This report is a result of a technical collection of publicly available information "
        "from online accounts and does not constitute personal data processing. If you intend "
        "to use this data for personal data processing or collection purposes, ensure your use "
        "complies with applicable laws and regulations in your jurisdiction (such as GDPR, "
        "CCPA, and similar).\n"
    )

    return "\n".join(lines)


def save_markdown_report(filename: str, context: dict, run_info: dict = None):
    content = generate_markdown_report(context, run_info)
    with open(filename, "w", encoding="utf-8") as f:
        f.write(content)


"""
REPORTS GENERATING
"""


def generate_report_template(is_pdf: bool):
    """
    HTML/PDF template generation
    """

    def get_resource_content(filename):
        path = os.path.join(maigret_path, "resources", filename)
        with open(path, encoding="utf-8") as f:
            return f.read()

    maigret_path = os.path.dirname(os.path.realpath(__file__))

    if is_pdf:
        template_content = get_resource_content("simple_report_pdf.tpl")
        css_content = get_resource_content("simple_report_pdf.css")
    else:
        template_content = get_resource_content("simple_report.tpl")
        css_content = None

    # autoescape: report data comes from scanned profiles and must be escaped
    # to avoid XSS in the generated report.
    template = Template(template_content, autoescape=True)
    template.globals["title"] = CaseConverter.snake_to_title  # type: ignore
    template.globals["detect_link"] = enrich_link_str  # type: ignore
    template.globals["as_list"] = _as_list  # type: ignore
    template.globals["is_internal_field"] = _is_internal_field  # type: ignore
    return template, css_content


COUNTRY_FIELDS = ("country", "country_code", "locale")


def _country_tag(pycountry, value) -> Optional[str]:
    """Lowercase ISO 3166 alpha-2 code for an extracted country-like value.

    Accepts a country name, a two-letter code or a locale such as "en_US" or
    "pt-BR" (the region part is used). Returns None when nothing matches.
    """
    if isinstance(value, (list, tuple)):
        value = value[0] if value else None
    if not isinstance(value, str) or not value.strip():
        return None
    value = value.strip()

    try:
        locale_match = re.fullmatch(r"[a-zA-Z]{2,3}[_-]([a-zA-Z]{2})", value)
        if locale_match:
            value = locale_match.group(1)
        if is_country_tag(value):
            country = pycountry.countries.get(alpha_2=value)
        else:
            # An exact name comes first: the fuzzy search also scores
            # subdivision names, and puts Nigeria (it has a Niger State)
            # above Niger.
            try:
                country = pycountry.countries.lookup(value)
            except LookupError:
                country = pycountry.countries.search_fuzzy(value)[0]
        return country.alpha_2.lower() if country else None
    except Exception as e:
        logging.debug("Pycountry exception: %s", str(e), exc_info=True)
        return None


def generate_report_context(username_results: list):
    brief_text = []
    usernames = {}
    extended_info_count = 0
    tags: Dict[str, int] = {}
    supposed_data: Dict[str, Any] = {}

    first_seen = None
    first_seen_dt = None

    # moved here to speed up the launch of Maigret
    import pycountry

    for username, id_type, results in username_results:
        found_accounts = 0
        new_ids = []
        usernames[username] = {"type": id_type}

        for website_name in results:
            dictionary = results[website_name]
            if dictionary.get("is_similar"):
                continue

            status = dictionary.get("status")
            if not status:  # FIXME: currently in case of timeout
                continue

            if status.ids_data:
                dictionary["ids_data"] = status.ids_data
                extended_info_count += 1

                # detect first seen
                created_at = status.ids_data.get("created_at")
                if created_at:
                    # Compare parsed datetimes, not raw strings: an
                    # unparseable first value used to stick in first_seen
                    # and poison every later comparison, so the report
                    # displayed it instead of the earliest real date.
                    try:
                        new_time = _parse_report_datetime(created_at)
                        if first_seen_dt is None or new_time < first_seen_dt:
                            first_seen_dt = new_time
                            first_seen = created_at
                    except Exception as e:
                        logging.debug(
                            "Problems with converting datetime %s: %s",
                            created_at,
                            str(e),
                            exc_info=True,
                        )

                for k, v in status.ids_data.items():
                    # suppose target data
                    field = "fullname" if k == "name" else k
                    if field not in supposed_data:
                        supposed_data[field] = []
                    supposed_data[field].append(v)
                    # suppose country
                    if k in COUNTRY_FIELDS:
                        tag = _country_tag(pycountry, v)
                        if tag:
                            tags[tag] = tags.get(tag, 0) + 1

            new_usernames = dictionary.get("ids_usernames")
            if new_usernames:
                for u, utype in new_usernames.items():
                    if u not in usernames:
                        new_ids.append((u, utype))
                        usernames[u] = {"type": utype}

            if status.status == MaigretCheckStatus.CLAIMED:
                found_accounts += 1
                dictionary["found"] = True
            else:
                continue

            # ignore non-exact search results
            if status.tags:
                for t in status.tags:
                    tags[t] = tags.get(t, 0) + 1

        brief_text.append(
            f"Search by {id_type} {username} returned {found_accounts} accounts."
        )

        if new_ids:
            ids_list = []
            for u, t in new_ids:
                ids_list.append(f"{u} ({t})" if t != "username" else u)
            brief_text.append("Found target's other IDs: " + ", ".join(ids_list) + ".")

    brief_text.append(f"Extended info extracted from {extended_info_count} accounts.")

    brief = " ".join(brief_text).strip()
    tuple_sort = lambda d: sorted(d, key=lambda x: x[1], reverse=True)

    if "global" in tags:
        # remove tag 'global' useless for country detection
        del tags["global"]

    first_username = username_results[0][0]
    countries_lists = list(filter(lambda x: is_country_tag(x[0]), tags.items()))
    interests_list = list(filter(lambda x: not is_country_tag(x[0]), tags.items()))

    filtered_supposed_data = filter_supposed_data(supposed_data)

    return {
        "username": first_username,
        "brief": brief,
        "results": username_results,
        "first_seen": first_seen,
        "interests_tuple_list": tuple_sort(interests_list),
        "countries_tuple_list": tuple_sort(countries_lists),
        "supposed_data": filtered_supposed_data,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


# A spreadsheet evaluates a cell that starts with one of these, so a scanned
# name or an extracted field shaped like a formula runs when the report is
# opened. Prefixing an apostrophe is the convention Excel, LibreOffice and
# Sheets all read as "literal text".
_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _csv_safe(value):
    """Return ``value`` so a spreadsheet reads it as text, not as a formula."""
    if isinstance(value, str) and value[:1] in _CSV_FORMULA_PREFIXES:
        return "'" + value
    return value


def generate_csv_report(username: str, results: dict, csvfile):
    writer = csv.writer(csvfile)
    writer.writerow(
        [
            "username",
            "name",
            "url_main",
            "url_user",
            "exists",
            "http_status",
            "error_reason",
        ]
    )
    for site in results:
        if results[site].get("is_similar"):
            continue
        status = 'Unknown'
        result_status = results[site].get("status")
        error_reason = _get_result_error_reason(result_status)
        if result_status:
            status = str(result_status.status)
        writer.writerow(
            [
                _csv_safe(username),
                _csv_safe(site),
                _csv_safe(results[site].get("url_main", "")),
                _csv_safe(results[site].get("url_user", "")),
                _csv_safe(status),
                results[site].get("http_status", 0),
                _csv_safe(error_reason),
            ]
        )


def _get_result_error_reason(result_status):
    if not result_status:
        return 'Unknown'

    if result_status.error:
        context = getattr(result_status.error, 'context', None)
        if context:
            return str(context)
        return str(result_status.error)

    if result_status.context:
        return str(result_status.context)

    if result_status.status == MaigretCheckStatus.UNKNOWN:
        return 'Unknown'

    return ''


def generate_txt_report(username: str, results: dict, file):
    exists_counter = 0
    for website_name in results:
        dictionary = results[website_name]
        if dictionary.get("is_similar"):
            continue
        if (
            dictionary.get("status")
            and dictionary["status"].status == MaigretCheckStatus.CLAIMED
        ):
            exists_counter += 1
            file.write(dictionary["url_user"] + "\n")
    file.write(f"Total Websites Username Detected On : {exists_counter}")


# Keys of a per-site result that exist only while the scan runs. They are not
# part of a report, and one of them cannot be serialized at all: `cookies`
# holds the aiohttp CookieJar of the run, so with --cookies-jar-file and a
# cookie matching the site, json.dumps raised
# "TypeError: Object of type CookieJar is not JSON serializable" and the whole
# report was lost after the scan had finished.
_INTERNAL_RESULT_FIELDS = ("cookies", "future", "checker")


def _result_for_json(site_result: dict) -> dict:
    """The reportable part of one per-site result, ready for json.dumps."""
    data = {
        key: value
        for key, value in site_result.items()
        if key not in _INTERNAL_RESULT_FIELDS
    }

    data["status"] = data["status"].json()

    # A result built by the web interface's streaming notifier carries the site
    # object only when the site is known to it; a missing entry is not a reason
    # to lose the whole report.
    site = data.get("site")
    if site is not None:
        data["site"] = site.json

    # An unranked site is given sys.maxsize so it sorts last (see
    # MaigretSite.__init__). That is a sort key, not a popularity rank, and
    # reporting it made every such account claim a rank of 9223372036854775807.
    if data.get("rank") == sys.maxsize:
        data["rank"] = None

    return data


def generate_json_report(username: str, results: dict, file, report_type):
    is_report_per_line = report_type.startswith("ndjson")
    all_json = {}

    for sitename in results:
        site_result = results[sitename]
        if not site_result.get("status"):
            continue

        if site_result["status"].status != MaigretCheckStatus.CLAIMED:
            continue

        data = _result_for_json(site_result)

        if is_report_per_line:
            data["sitename"] = sitename
            file.write(json.dumps(data) + "\n")
        else:
            all_json[sitename] = data

    if not is_report_per_line:
        file.write(json.dumps(all_json))


"""
XMIND Functions
"""


_XMIND_MANIFEST_PATH = "META-INF/manifest.xml"
_XMIND_MANIFEST_NAMESPACE = "urn:xmind:xmap:xmlns:manifest:1.0"
_XMIND_ZIP_EPOCH = (1980, 1, 1, 0, 0, 0)


def _xmind_member_media_type(name):
    if name.endswith('/'):
        return ''
    if name.endswith('.xml'):
        return 'text/xml'
    if name.endswith('.json'):
        return 'application/json'
    return 'application/octet-stream'


def _build_xmind_manifest(member_names):
    ElementTree.register_namespace('', _XMIND_MANIFEST_NAMESPACE)
    root = ElementTree.Element(
        f'{{{_XMIND_MANIFEST_NAMESPACE}}}manifest', {'password-hint': ''}
    )
    for name in member_names:
        ElementTree.SubElement(
            root,
            f'{{{_XMIND_MANIFEST_NAMESPACE}}}file-entry',
            {
                'full-path': name,
                'media-type': _xmind_member_media_type(name),
            },
        )
    return ElementTree.tostring(root, encoding='utf-8', xml_declaration=True)


def _validate_xmind_archive(filename, expected_names):
    with zipfile.ZipFile(filename) as archive:
        invalid_member = archive.testzip()
        if invalid_member is not None:
            raise ValueError(f'Invalid XMind ZIP member: {invalid_member}')

        names = archive.namelist()
        if names != expected_names:
            raise ValueError('Rewritten XMind archive has unexpected members')
        if names.count(_XMIND_MANIFEST_PATH) != 1:
            raise ValueError('Rewritten XMind archive must contain one manifest')

        manifest = ElementTree.fromstring(archive.read(_XMIND_MANIFEST_PATH))
        entry_tag = f'{{{_XMIND_MANIFEST_NAMESPACE}}}file-entry'
        manifest_names = [
            entry.attrib.get('full-path') for entry in manifest.findall(entry_tag)
        ]
        if manifest_names != expected_names:
            raise ValueError('XMind manifest does not list every archive member')


def _normalize_xmind_archive(filename):
    """Atomically add the manifest required by current XMind readers."""
    archive_path = os.fspath(filename)
    archive_dir = os.path.dirname(os.path.abspath(archive_path))
    archive_mode = os.stat(archive_path).st_mode & 0o7777
    temporary_fd, temporary_path = tempfile.mkstemp(
        prefix=f'.{os.path.basename(archive_path)}.',
        suffix='.tmp',
        dir=archive_dir,
    )
    os.close(temporary_fd)

    try:
        with zipfile.ZipFile(archive_path) as source:
            members = [
                member
                for member in source.infolist()
                if member.filename != _XMIND_MANIFEST_PATH
            ]
            expected_names = [member.filename for member in members]
            expected_names.append(_XMIND_MANIFEST_PATH)
            manifest = _build_xmind_manifest(expected_names)

            with zipfile.ZipFile(temporary_path, mode='w') as target:
                target.comment = source.comment
                for member in members:
                    target.writestr(member, source.read(member))

                manifest_info = zipfile.ZipInfo(
                    _XMIND_MANIFEST_PATH, date_time=_XMIND_ZIP_EPOCH
                )
                manifest_info.compress_type = zipfile.ZIP_DEFLATED
                manifest_info.create_system = 3
                manifest_info.external_attr = 0o100644 << 16
                target.writestr(manifest_info, manifest)

        # Flush through a writable handle, and before the chmod: Windows
        # implements fsync as FlushFileBuffers, which needs write access and
        # raises EBADF on a read-only handle. Doing it after the chmod would
        # also fail to reopen the file at all when archive_mode is read-only.
        with open(temporary_path, 'rb+') as temporary_file:
            os.fsync(temporary_file.fileno())
        os.chmod(temporary_path, archive_mode)
        _validate_xmind_archive(temporary_path, expected_names)
        os.replace(temporary_path, archive_path)
    except BaseException:
        try:
            os.unlink(temporary_path)
        except FileNotFoundError:
            pass
        raise


def save_xmind_report(filename, username, results):
    if xmind is None:
        raise RuntimeError(
            "The XMind report needs the optional 'XMind' package "
            "(pip install XMind); it is not installed"
        )

    # Start with a fresh workbook, but keep the previous report until the new
    # archive has been saved, normalized and validated successfully.
    report_path = os.path.abspath(os.fspath(filename))
    with tempfile.TemporaryDirectory(
        prefix=f'.{os.path.basename(report_path)}.', dir=os.path.dirname(report_path)
    ) as staging_dir:
        staging_path = os.path.join(staging_dir, os.path.basename(report_path))
        workbook = xmind.load(staging_path)
        sheet = workbook.getPrimarySheet()
        design_xmind_sheet(sheet, username, results)
        xmind.save(workbook, path=staging_path)
        _normalize_xmind_archive(staging_path)
        os.replace(staging_path, report_path)


_XML_ILLEGAL_CHARS = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def _xmind_text(value) -> str:
    """Text for an XMind title or label.

    XMind stores them in XML, which cannot carry most control characters. A
    scraped bio with one in it left content.xml not well-formed and the whole
    .xmind file unreadable, so they are dropped.
    """
    return _XML_ILLEGAL_CHARS.sub("", str(value))


def add_xmind_subtopic(userlink, k, v, supposed_data):
    currentsublabel = userlink.addSubTopic()
    field = "fullname" if k == "name" else k
    if field not in supposed_data:
        supposed_data[field] = []
    supposed_data[field].append(v)
    currentsublabel.setTitle(_xmind_text("%s: %s" % (k, v)))


def design_xmind_sheet(sheet, username, results):
    alltags: Dict[str, Any] = {}
    supposed_data: Dict[str, Any] = {}

    sheet.setTitle(_xmind_text("%s Analysis" % (username)))
    root_topic1 = sheet.getRootTopic()
    root_topic1.setTitle(_xmind_text(username))

    undefinedsection = root_topic1.addSubTopic()
    undefinedsection.setTitle("Undefined")
    alltags["undefined"] = undefinedsection
    error_section = None

    for website_name in results:
        dictionary = results[website_name]
        if dictionary.get("is_similar"):
            continue

        result_status = dictionary.get("status")
        if not result_status or result_status.status != MaigretCheckStatus.CLAIMED:
            error_reason = _get_result_error_reason(result_status)
            if not error_reason:
                continue

            if error_section is None:
                error_section = root_topic1.addSubTopic()
                error_section.setTitle("Errors")

            userlink = error_section.addSubTopic()
            userlink.setTitle(_xmind_text(f"{website_name}: {error_reason}"))
            if dictionary.get("url_user"):
                userlink.addLabel(_xmind_text(dictionary["url_user"]))
            continue

        stripped_tags = list(map(lambda x: x.strip(), result_status.tags))
        normalized_tags = list(
            filter(lambda x: x and not is_country_tag(x), stripped_tags)
        )

        category = None
        for tag in normalized_tags:
            if tag not in alltags:
                tagsection = root_topic1.addSubTopic()
                tagsection.setTitle(_xmind_text(tag))
                alltags[tag] = tagsection
            # A section created for an earlier site is still this site's section.
            # Setting the category only when a section was created filed every
            # site after the first one for a tag under "Undefined".
            category = tag

        section = alltags[category] if category else undefinedsection
        userlink = section.addSubTopic()
        userlink.addLabel(_xmind_text(result_status.site_url_user))

        ids_data = result_status.ids_data or {}
        for k, v in ids_data.items():
            if _is_internal_field(k):
                continue
            # suppose target data
            if isinstance(v, list):
                for currentval in v:
                    add_xmind_subtopic(userlink, k, currentval, supposed_data)
            else:
                add_xmind_subtopic(userlink, k, v, supposed_data)

    # add supposed data
    filtered_supposed_data = filter_supposed_data(supposed_data)
    if len(filtered_supposed_data) > 0:
        undefinedsection = root_topic1.addSubTopic()
        undefinedsection.setTitle("SUPPOSED DATA")
        for k, v in filtered_supposed_data.items():
            currentsublabel = undefinedsection.addSubTopic()
            currentsublabel.setTitle(_xmind_text("%s: %s" % (k, v)))
