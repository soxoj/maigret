"""Reachability checks for the Tor and I2P gateways.

Sites with protocol ``tor`` or ``i2p`` can only be reached through a local
gateway. When the gateway is not running, every such site would fail on its
own with a connection error. Probing the gateway once up front lets Maigret
report a single clear message and mark those sites as skipped.
"""

import asyncio
from typing import Any, Dict, Mapping, Optional, Tuple
from urllib.parse import urlparse

DEFAULT_PORTS = {
    'socks5': 1080,
    'socks5h': 1080,
    'socks4': 1080,
    'http': 80,
    'https': 443,
}

GATEWAY_NAMES = {'tor': 'Tor', 'i2p': 'I2P'}


def proxy_endpoint(url: str) -> Optional[Tuple[str, int]]:
    """Return (host, port) of a proxy URL, or None when it cannot be parsed."""
    try:
        parsed = urlparse(url)
        host = parsed.hostname
        port = parsed.port or DEFAULT_PORTS.get(parsed.scheme)
    except ValueError:
        return None
    if not host or not port:
        return None
    return host, port


async def gateway_error(url: str, timeout: float = 3.0) -> Optional[str]:
    """Try a TCP connection to the proxy. Return None when it accepts the
    connection, otherwise a short reason."""
    endpoint = proxy_endpoint(url)
    if endpoint is None:
        return 'invalid proxy URL'
    host, port = endpoint
    try:
        _, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port), timeout=timeout
        )
    except asyncio.TimeoutError:
        return 'connection timed out'
    except OSError as e:
        return e.strerror or e.__class__.__name__
    writer.close()
    try:
        await writer.wait_closed()
    except OSError:
        pass
    return None


async def preflight_gateways(
    site_dict: Mapping[str, Any],
    tor_proxy: Optional[str],
    i2p_proxy: Optional[str],
    warn,
    cache: Optional[Dict[str, Optional[str]]] = None,
    timeout: float = 3.0,
) -> Tuple[Optional[str], Optional[str]]:
    """Check the gateways the selected sites need.

    Returns the (tor_proxy, i2p_proxy) to use. A gateway that is not reachable
    is replaced by None, so its sites are reported as skipped, and ``warn`` is
    called once with an explanation. ``cache`` remembers results across
    several usernames.
    """
    if cache is None:
        cache = {}
    proxies = {'tor': tor_proxy, 'i2p': i2p_proxy}
    needed = {site.protocol for site in site_dict.values()} & set(proxies)

    for protocol in sorted(needed):
        url = proxies[protocol]
        if not url:
            continue
        if url not in cache:
            cache[url] = await gateway_error(url, timeout)
            if cache[url]:
                count = sum(1 for s in site_dict.values() if s.protocol == protocol)
                warn(
                    f'{GATEWAY_NAMES[protocol]} gateway {url} is not reachable '
                    f'({cache[url]}): skipping {count} {protocol} site(s). '
                    f'Start the daemon or set --{protocol}-proxy.'
                )
        if cache[url]:
            proxies[protocol] = None

    return proxies['tor'], proxies['i2p']
