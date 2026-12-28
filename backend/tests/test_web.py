"""Links chosen by users, against a real server on this computer."""

import gzip
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import httpx
import pytest

from app import web
from app.web import SourceError


@pytest.fixture
def server(monkeypatch):
    """Answers as site.test. This computer counts as public here, or nothing could be fetched."""
    seen = {"hosts": [], "sent": 0, "lookups": []}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_): ...

        def do_GET(self):
            seen["hosts"].append(self.headers["Host"])
            routes = {
                "/ok": (200, {"Content-Type": "text/html; charset=latin-1"}, "Gr\xfc\xdfe".encode("latin-1")),
                "/zip": (200, {"Content-Encoding": "gzip"}, gzip.compress(b"hello")),
                "/bomb": (200, {"Content-Encoding": "gzip"}, gzip.compress(b"0" * 50_000_000)),
                "/bomb2": (200, {"Content-Encoding": "gzip, gzip"}, gzip.compress(gzip.compress(b"0" * 50_000_000))),
                "/move": (302, {"Location": "/ok"}, b""),
                "/loop": (302, {"Location": "/loop"}, b""),
                "/inside": (302, {"Location": f"http://inside.test:{port}/ok"}, b""),
            }
            if self.path in ("/endless", "/endless-move"):
                self.send_response(200 if self.path == "/endless" else 302)
                self.send_header("Location", "/ok")
                self.end_headers()
                try:
                    for _ in range(400):
                        seen["sent"] += self.wfile.write(b"x" * 100_000)
                except OSError:
                    pass  # they hung up
                return
            status, headers, body = routes[self.path]
            self.send_response(status)
            for name, value in headers.items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    running = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = running.server_address[1]
    Thread(target=running.serve_forever, daemon=True).start()
    real = socket.getaddrinfo

    def lookup(host, *args, **kw):
        seen["lookups"].append(host)
        fake = {"site.test": "127.0.0.1", "inside.test": "10.0.0.1"}
        return real(fake.get(host, host), *args, **kw)

    monkeypatch.setattr(socket, "getaddrinfo", lookup)
    check = web._is_public
    monkeypatch.setattr(web, "_is_public", lambda a: a == "127.0.0.1" or check(a))
    yield f"http://site.test:{port}", seen
    running.shutdown()
    running.server_close()


def get(url):
    with web.client() as client:
        return web.download(client, url)


def test_reads_pages_and_follows_redirects(server):
    base, _ = server
    assert get(f"{base}/ok").text == "Grüße"
    assert get(f"{base}/zip").content == b"hello"
    moved = get(f"{base}/move")
    assert moved.text == "Grüße" and str(moved.url) == f"{base}/ok"


def test_the_checked_address_is_the_one_used(server):
    """A second lookup could be answered with a private address."""
    base, seen = server
    get(f"{base}/ok")
    assert seen["lookups"].count("site.test") == 1
    assert seen["hosts"] == [base.removeprefix("http://")]


def test_redirects_into_the_private_network_are_refused(server):
    with pytest.raises(SourceError, match="private"):
        get(f"{server[0]}/inside")


@pytest.mark.parametrize("path", ["/bomb", "/endless"])
def test_large_pages_stop_early(server, path):
    with pytest.raises(SourceError, match="too large"):
        get(server[0] + path)
    assert server[1]["sent"] < 30_000_000  # some is on its way when we hang up


def test_the_page_of_a_redirect_is_not_read(server):
    assert get(f"{server[0]}/endless-move").text == "Grüße"
    assert server[1]["sent"] < 30_000_000


def test_other_ways_to_waste_time(server, monkeypatch):
    with pytest.raises(SourceError, match="format"):
        get(f"{server[0]}/bomb2")
    with pytest.raises(SourceError, match="redirects"):
        get(f"{server[0]}/loop")
    monkeypatch.setattr(web, "MAX_SECONDS", -1)
    with pytest.raises(SourceError, match="too long"):
        get(f"{server[0]}/ok")


def test_unknown_names_are_an_ordinary_failure():
    with pytest.raises(httpx.ConnectError):
        get("http://nothing-here.invalid/")


@pytest.mark.parametrize("address", [
    "127.0.0.1", "10.1.2.3", "172.17.0.1", "192.168.0.1", "169.254.169.254", "100.64.0.1", "0.0.0.0", "224.0.0.1",
    "::1", "::", "fe80::1%eth0", "fd00::1", "ff02::1", "::ffff:127.0.0.1", "2002:7f00:1::", "64:ff9b::a00:1",
])  # fmt: skip
def test_private_addresses(address):
    assert not web._is_public(address)


def test_public_addresses():
    assert web._is_public("1.1.1.1") and web._is_public("2606:4700::1111") and web._is_public("64:ff9b::101:101")
