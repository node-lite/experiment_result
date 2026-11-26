"""Minimal counting forward proxy for external network measurement.

HTTPS is tunnelled (CONNECT); bytes are counted on the wire, so they include
TLS record overhead.  HTTP is forwarded and counted the same way.  The proxy
never blocks traffic; for CTDP local-registry runs use NO_PROXY for 127.0.0.1.
"""
from __future__ import annotations

import socket
import threading
import time
from dataclasses import dataclass, field

BUFSIZE = 65536


@dataclass
class Conn:
    host: str
    port: int
    scheme: str
    up: int = 0
    down: int = 0
    start: float = field(default_factory=time.time)
    end: float | None = None


class CountingProxy:
    def __init__(self) -> None:
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind(("127.0.0.1", 0))
        self._sock.listen(256)
        self._lock = threading.Lock()
        self.connections: list[Conn] = []
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self._sock.getsockname()[1]}"

    def snapshot(self) -> int:
        with self._lock:
            return len(self.connections)

    def since(self, index: int) -> list[Conn]:
        with self._lock:
            return list(self.connections[index:])

    def close(self) -> None:
        self._stop.set()
        try:
            self._sock.close()
        finally:
            self._thread.join(timeout=5)

    # ------------------------------------------------------------------
    def _serve(self) -> None:
        while not self._stop.is_set():
            try:
                client, _ = self._sock.accept()
            except OSError:
                return
            threading.Thread(target=self._handle, args=(client,), daemon=True).start()

    def _handle(self, client: socket.socket) -> None:
        try:
            client.settimeout(60)
            head = b""
            while b"\r\n\r\n" not in head and len(head) < 65536:
                chunk = client.recv(8192)
                if not chunk:
                    return
                head += chunk
            line, _, rest = head.partition(b"\r\n")
            parts = line.decode("latin-1").split()
            if len(parts) < 2:
                return
            method, target = parts[0], parts[1]
            if method == "CONNECT":
                host, _, port_s = target.partition(":")
                self._tunnel(client, host, int(port_s or 443), "https", b"", client)
                return
            # plain HTTP absolute-form
            from urllib.parse import urlsplit
            u = urlsplit(target)
            host, port, scheme = u.hostname or "", u.port or 80, u.scheme or "http"
            upstream = socket.create_connection((host, port), timeout=60)
            conn = Conn(host, port, scheme)
            with self._lock:
                self.connections.append(conn)
            # strip proxy-specific headers
            headers = []
            for h in rest.split(b"\r\n"):
                if not h:
                    continue
                name = h.split(b":", 1)[0].lower()
                if name in (b"proxy-connection", b"proxy-authorization"):
                    continue
                headers.append(h)
            request = line + b"\r\n" + b"\r\n".join(headers) + b"\r\n\r\n"
            upstream.sendall(request)
            conn.up += len(request)
            self._relay(client, upstream, conn)
        except Exception:
            pass
        finally:
            try:
                client.close()
            except OSError:
                pass

    def _tunnel(self, client, host, port, scheme, initial, _):
        try:
            upstream = socket.create_connection((host, port), timeout=60)
        except OSError:
            client.sendall(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\n\r\n")
            return
        conn = Conn(host, port, scheme)
        with self._lock:
            self.connections.append(conn)
        client.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
        conn.down += 39
        self._relay(client, upstream, conn)
        try:
            upstream.close()
        except OSError:
            pass

    def _relay(self, client, upstream, conn: Conn):
        def pipe(src, dst, attr):
            try:
                while True:
                    data = src.recv(BUFSIZE)
                    if not data:
                        break
                    dst.sendall(data)
                    setattr(conn, attr, getattr(conn, attr) + len(data))
            except OSError:
                pass
            finally:
                try:
                    dst.shutdown(socket.SHUT_WR)
                except OSError:
                    pass
        t = threading.Thread(target=pipe, args=(upstream, client, "down"), daemon=True)
        t.start()
        pipe(client, upstream, "up")
        t.join(timeout=120)
        conn.end = time.time()
