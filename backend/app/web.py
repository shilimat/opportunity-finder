"""Downloads pages from links that users choose, without reaching private networks or running out of memory."""

import ipaddress
import socket
import time

import httpx

USER_AGENT = "opportunity-finder/0.1"
MAX_BYTES = 5_000_000
MAX_SECONDS = 60  # for one page, however slowly it arrives
MAX_REDIRECTS = 5
MAX_ADDRESSES = 4
_NAT64 = ipaddress.ip_network("64:ff9b::/96")


class SourceError(Exception):
    """A problem worth showing to the user."""


class Unreachable(SourceError):
    """No answer at all, which may be down to our own connection."""


def _is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address.partition("%")[0])
    if ip.version == 6:
        inside = ip.ipv4_mapped or ip.sixtofour or (ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF) if ip in _NAT64 else None)
        if inside:
            return _is_public(str(inside))
    return ip.is_global and not ip.is_multicast


def _addresses(host: str) -> list[str]:
    try:
        found = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except UnicodeError as e:  # a name no address can have
        raise SourceError("That link isn't a valid address.") from e
    except OSError as e:
        raise httpx.ConnectError(str(e)) from e
    addresses = list(dict.fromkeys(info[4][0] for info in found))
    if not all(_is_public(a) for a in addresses):
        raise SourceError("That link points to a private address.")
    return addresses[:MAX_ADDRESSES]


class PublicTransport(httpx.BaseTransport):
    """Looks a name up once, checks the answer and connects to exactly that address.

    Letting the client look it up again would let a site answer with a private address the second time.
    """

    def __init__(self):
        # One per host: sites can share an address, but must not share a connection.
        self._hosts: dict[str, httpx.HTTPTransport] = {}

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        host = request.url.host
        transport = self._hosts.setdefault(host, httpx.HTTPTransport())
        problem: Exception = httpx.ConnectError("No address found.")
        for address in _addresses(host):
            direct = httpx.Request(
                request.method,
                request.url.copy_with(host=address),
                headers=request.headers,  # keeps the real name in Host
                stream=request.stream,
                extensions={**request.extensions, "sni_hostname": host},  # and in the certificate check
            )
            try:
                return transport.handle_request(direct)
            except (httpx.ConnectError, httpx.ConnectTimeout) as e:
                problem = e
        raise problem

    def close(self) -> None:
        for transport in self._hosts.values():
            transport.close()


def client() -> httpx.Client:
    return httpx.Client(
        transport=PublicTransport(),
        headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"},
        timeout=httpx.Timeout(30, connect=10),
    )


def _read(response: httpx.Response, deadline: float) -> bytes:
    # Compressing something twice can hide a huge page in a few bytes.
    if response.headers.get("content-encoding", "identity").strip().lower() not in ("identity", "gzip", "deflate"):
        raise SourceError("The page came in a format the app can't read.")
    content = bytearray()
    for chunk in response.iter_bytes():
        content += chunk
        if len(content) > MAX_BYTES:
            raise SourceError("That page is too large to read.")
        if time.monotonic() > deadline:
            raise SourceError("That page took too long to load.")
    return bytes(content)


def download(client: httpx.Client, url: str, query: dict | None = None) -> httpx.Response:
    """Follows redirects itself: the client would read their pages whole, whatever their size."""
    deadline = time.monotonic() + MAX_SECONDS
    request = client.build_request("POST" if query else "GET", url, json=query)
    for _ in range(MAX_REDIRECTS + 1):
        response = client.send(request, stream=True)
        try:
            if response.next_request is None:
                content = _read(response, deadline)
                headers = [(k, v) for k, v in response.headers.multi_items() if k.lower() == "content-type"]
                return httpx.Response(response.status_code, headers=headers, content=content, request=request)
            request = response.next_request
        finally:
            response.close()
    raise SourceError("That link redirects too many times.")
