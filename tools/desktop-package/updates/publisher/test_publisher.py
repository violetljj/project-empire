"""No live pushes, even if the environment contains a real CNB token."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZIP_DEFLATED

from cryptography.exceptions import InvalidSignature
from requests import Response

from catalog import EXE, VERSION, INVENTORY, PART, digest, pack, promote_layout
from registry import BASE, Registry, push
from signing import ROOT, decode, encode, init, verify


class OfflineCNB:
    """Simulate the CNB endpoints and check upload and anonymous pull boundaries."""
    repo = "club/game/desktop"
    prefix = f"/v2/{repo}/"

    def __init__(self):
        self.entries, self.writes = {}, []
        self.public = True
        self.location = self.prefix + "blobs/uploads/session?state=opaque"

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    @staticmethod
    def reply(code, body=b"", **headers):
        response = Response()
        response.status_code = code
        response._content = body
        response._content_consumed = True
        response.headers.update(headers)
        return response

    def get(self, url, params, auth, **kwargs):
        assert url == BASE + "/service/token"
        assert params["service"] == "cnb-registry"
        assert auth in (None, ("cnb", "test"))
        scope = "pull,push" if auth else "pull"
        assert params["scope"] == f"repository:{self.repo}:{scope}"
        return self.reply(200, encode({"token": scope}))

    def request(self, method, url, headers, params, data, **kwargs):
        assert kwargs["allow_redirects"] is False
        assert url.startswith(BASE + self.prefix)
        key = url.removeprefix(BASE + self.prefix)
        auth = headers["Authorization"]
        if method in {"GET", "HEAD"}:
            if auth == "Bearer pull" and not self.public:
                return self.reply(403)
            if key not in self.entries:
                return self.reply(404)
            return self.reply(200, self.entries[key])
        assert auth == "Bearer pull,push"
        if method == "POST":
            assert key == "blobs/uploads/"
            return self.reply(202, Location=self.location)
        assert method == "PUT"
        if key.startswith("blobs/"):
            assert url == BASE + self.location
            data = data.read()
            assert params["digest"] == "sha256:" + digest(data)
            key = "blobs/" + params["digest"]
        self.entries[key] = data
        self.writes.append(key)
        return self.reply(201)


class PublisherFixture(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(StringIO()))  # Simulated pushes must not look like live logs.
        base = ROOT / "tmp/cnb-updates/_scratch/publisher"
        base.mkdir(exist_ok=True, parents=True)
        work = TemporaryDirectory(dir=base)
        self.addCleanup(work.cleanup)
        self.folder = Path(work.name)
        self.private, self.pub = self.folder / "key", self.folder / "pub"
        init(self.private, self.pub)
        self.public = self.pub.read_bytes()
        self.files = {EXE: b"a", "hud/index.html": b"b", "assets/manifest.json": b"{}",
                      "relay/node.exe": b"stub", "检查安装.cmd": b"example", "hud/empty": b""}

    def build(self, serial=1, extra=None, swap=None, dest="layout", metadata=None):
        archive, out = self.folder / "模拟 发行包.zip", self.folder / dest
        rows = {k: {"bytes": len(v), "sha256": digest(v)} for k, v in self.files.items()}
        inventory = encode({"schema": 1, "items": rows})
        version = encode({**(metadata or {}), "schema": 1, "files": len(rows), "executableSha256": rows[EXE]["sha256"],
                          "payloadSha256": digest(inventory)})
        with ZipFile(archive, "w") as z:
            for k, v in {**self.files, **(swap or {})}.items():
                z.writestr(k, v, compress_type=ZIP_DEFLATED if k.startswith("hud/") else 0)
            z.writestr(VERSION, version)
            z.writestr(INVENTORY, inventory)
            if extra:
                z.writestr(extra, b"unknown")
        pack(self.private, archive, out, serial, f"0.0.{serial}", "测试")
        return out

    def catalog(self, out):
        layers = decode((out / "stable.json").read_bytes())["layers"]
        path = out / "blobs/sha256" / layers[0]["digest"].split(":")[1]
        return verify(self.public, path.read_bytes())


class PublishTests(PublisherFixture):
    def test_temporary_windows_lock_does_not_overwrite_a_competing_release(self):
        lock = PermissionError("busy")
        lock.winerror = 5
        out = self.folder / "candidate"
        with patch("catalog.time.sleep"), patch("catalog.os.rename", side_effect=[lock, None]) as rename:
            promote_layout(self.folder / "work", out)
            self.assertEqual(rename.call_count, 2)
        out.mkdir()
        with patch("catalog.os.rename", side_effect=lock) as rename, self.assertRaises(PermissionError):
            promote_layout(self.folder / "work", out)
        self.assertEqual(rename.call_count, 1)

    def test_round_trip_and_idempotent_retry(self):
        self.files["assets/test"] = bytes(PART + 1)
        out = self.build()
        check = self.catalog(out)
        self.assertEqual(check["notes"], "测试")
        self.assertEqual(len(self.public), 65)
        self.assertEqual(self.public[0], 4)
        seen = set()
        for item in check["packs"]:
            data = out / "blobs/sha256" / item["sha256"]
            self.assertEqual(digest(data.read_bytes()), item["sha256"])
            with data.open("rb") as reader:
                self.assertEqual([digest(b) for b in iter(lambda: reader.read(PART), b"")], item["parts"])
            with ZipFile(data) as z:
                for file in item["files"]:
                    path = file["path"]
                    seen.add(path)
                    self.assertEqual(digest(z.read(path)), file["sha256"])
        self.assertEqual(seen, set(self.files) | {VERSION, INVENTORY})
        init(self.private, self.pub)
        retry = self.build(dest="retry")
        self.assertEqual((out / "stable.json").read_bytes(), (retry / "stable.json").read_bytes())
        with self.assertRaises(FileExistsError):
            self.build()

    def test_dirty_archive_and_unsafe_names_never_commit(self):
        for name in ("../bad", "/a", "AUX.txt", "C:/bad", "a:b", "a /x", "AUX", "a/b.", "HUD/index.html",
                     "unlisted.txt", "hud", "hud/index.html/trick"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.build(extra=name)
        with self.assertRaisesRegex(ValueError, "content"):
            self.build(swap={"hud/index.html": b"c"})
        self.assertFalse((self.folder / "layout").exists())

    def test_updated_hud_reuses_other_packs_and_rejects_wrong_signer(self):
        orig = self.build()
        self.files["hud/index.html"] = b"d"
        updated = self.build(serial=2, dest="second")
        def bundles(path):
            return {f["path"]: b["sha256"] for b in self.catalog(path)["packs"] for f in b["files"]}
        a, b = bundles(orig), bundles(updated)
        self.assertEqual(a[EXE], b[EXE])
        self.assertEqual(a["assets/manifest.json"], b["assets/manifest.json"])
        self.assertNotEqual(a["hud/index.html"], b["hud/index.html"])
        self.assertNotEqual(a[INVENTORY], b[INVENTORY])
        other = self.folder / "other.pub"
        init(self.folder / "other.key", other)
        self.public = other.read_bytes()
        with self.assertRaises(InvalidSignature):
            self.catalog(orig)

    def test_push_is_repeatable_monotonic_and_stable_is_last(self):
        service = OfflineCNB()
        with patch("registry.requests.Session", return_value=service):
            one = self.build()
            push(one, service.repo, self.public, "test")
            self.assertEqual(service.writes[-2:], ["manifests/v1", "manifests/stable"])
            service.writes.clear()
            push(one, service.repo, self.public, "test")
            self.assertEqual(service.writes, [])
            self.files[EXE] = b"y"
            with self.assertRaisesRegex(ValueError, "same serial"):
                push(self.build(dest="conflict"), service.repo, self.public, "test")
            two = self.build(serial=2, dest="two")
            push(two, service.repo, self.public, "test")
            self.assertEqual(service.writes[-2:], ["manifests/v2", "manifests/stable"])
            self.assertEqual(len(service.writes), 5)  # EXE, support, envelope and two tags.
            with self.assertRaisesRegex(ValueError, "regress"):
                push(one, service.repo, self.public, "test")

    def test_visibility_and_local_integrity_gate(self):
        service = OfflineCNB()
        with patch("registry.requests.Session", return_value=service):
            out = self.build()
            service.public = False
            with self.assertRaisesRegex(RuntimeError, "403"):
                push(out, service.repo, self.public, "test")
            self.assertNotIn("manifests/stable", service.writes)
            service.writes.clear()
            service.public = True
            push(out, service.repo, self.public, "test")
            self.assertEqual(service.writes, ["manifests/stable"])
            first = self.catalog(out)["packs"][0]
            (out / "blobs/sha256" / first["sha256"]).write_bytes(b"not signed")
            with self.assertRaisesRegex(ValueError, "Modified local blob"):
                push(out, service.repo, self.public, "test")

    def test_upload_url_cannot_steal_publisher_credentials(self):
        service = OfflineCNB()
        service.location = "https://elsewhere.invalid/upload"
        client = Registry(service, service.repo, "test")
        with self.assertRaisesRegex(ValueError, "location"):
            client.upload(self.pub)
        self.assertEqual(service.writes, [])


if __name__ == "__main__":
    unittest.main()
