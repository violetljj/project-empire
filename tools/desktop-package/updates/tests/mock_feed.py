"""Loopback-only CNB fixture. Uses the real publisher's layout; no upload or credentials."""
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from random import Random
import re
from threading import Thread
from urllib.parse import parse_qs, urlsplit
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile


def _encode(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def fixture(zip_path, version, exe_path):
    """Only update.txt and its inventory/version records change across builds."""
    files = {
        "empire-client.exe": Path(exe_path).read_bytes(),
        "update.txt": str(version).encode("utf-8"),
        "assets/world.bin": Random(20261229).randbytes(17 * 1024**2),
        "assets/manifest.json": b"{}",
        "hud/index.html": b"<title>Empire fixture</title>",
        "快速开始.txt": "签名更新测试".encode("utf-8"),
    }
    index = {
        name: {"bytes": len(data), "sha256": sha256(data).hexdigest(), "status": "build_record"}
        for name, data in files.items()
    }
    inventory = _encode({"schema": 1, "items": index, "counts": {"build_record": len(index)},
                         "excludes": ["support/inventory.json", "support/version.json"]})
    files["support/inventory.json"] = inventory
    files["support/version.json"] = _encode({
        "schema": 1, "files": len(index), "target": "windows-x86_64", "profile": "universal",
        "version": str(version), "executableSha256": index["empire-client.exe"]["sha256"],
        "payloadSha256": sha256(inventory).hexdigest(),
    })
    with ZipFile(zip_path, "x") as archive:
        for path, raw in files.items():
            method = ZIP_STORED if path.endswith(".bin") else ZIP_DEFLATED
            archive.writestr(path, raw, compress_type=method)


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def _send(self, data, mime="application/octet-stream", span=None):
        self.send_response(206 if span else 200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        if span:
            self.send_header("Content-Range", "bytes {}-{}/{}".format(*span))
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass  # cancellation during a parallel transfer

    def do_GET(self):
        feed = self.server.feed
        if feed.fail:
            return self.send_error(503)
        layout = Path(feed.layout)
        url = urlsplit(self.path)
        if url.path == "/service/token":
            params = parse_qs(url.query)
            if params.get("service") != ["cnb-registry"] or not re.fullmatch(
                    r"repository:[a-z0-9_./-]+:pull", params.get("scope", [""])[0]):
                return self.send_error(400)
            feed.tokens += 1
            return self._send(_encode({"token": f"anonymous.{feed.tokens}"}), "application/json")
        if self.headers.get("Authorization") != f"Bearer anonymous.{feed.tokens}" or feed.tokens == 0:
            return self.send_error(401)
        if re.fullmatch(r"/v2/[a-z0-9_./-]+/manifests/stable", url.path):
            return self._send((layout / "stable.json").read_bytes(),
                              "application/vnd.oci.image.manifest.v1+json")
        match = re.fullmatch(r"/v2/[a-z0-9_./-]+/blobs/sha256:([0-9a-f]{64})", url.path)
        if not match:
            return self.send_error(404)
        digest = match[1]
        blob = layout / "blobs/sha256" / digest
        if not blob.is_file():
            return self.send_error(404)
        if "Range" not in self.headers:
            return self._send(blob.read_bytes())
        interval = re.fullmatch(r"bytes=(\d+)-(\d+)", self.headers["Range"])
        if not interval:
            return self.send_error(416)
        start, end = map(int, interval.groups())
        size = blob.stat().st_size
        if not 0 <= start <= end < size:
            return self.send_error(416)
        feed.ranges.append((digest, start, end))
        with blob.open("rb") as source:
            source.seek(start)
            data = source.read(end - start + 1)
        if feed.corrupt:
            data = bytes([data[0] ^ 1]) + data[1:]
        self._send(data, span=(start, end, size))


class Feed:
    def __init__(self, layout_path):
        self.layout = layout_path
        self.ranges = []
        self.fail = self.corrupt = False
        self.tokens = 0

    def __enter__(self):
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self._server.feed = self
        self.origin = f"http://127.0.0.1:{self._server.server_port}"
        self._thread = Thread(target=self._server.serve_forever, args=(0.05,), daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *_):
        self._server.shutdown()
        self._thread.join()
        self._server.server_close()
