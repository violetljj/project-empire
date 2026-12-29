"""CNB OCI publication. Only push() contacts the registry. Never include server bodies in errors."""
from hashlib import file_digest
import re
import time
from urllib.parse import urljoin, urlsplit

import requests

from catalog import DATA, HEX, MANIFEST, digest, manifest_for
from signing import MAX_ENVELOPE, decode, verify

BASE = "https://oci.cnb.cool"
MAX_MANIFEST = 4 * 1024**2
COMPONENT = r"[a-z0-9]+(?:(?:[._]|__|-+)[a-z0-9]+)*"


def check_repo(repo):
    if not re.fullmatch(rf"{COMPONENT}(?:/{COMPONENT})+", repo) or len(repo) > 255:
        raise ValueError("Expected a lowercase CNB OCI path: group/repo/desktop (no URL or tag)")


def blob_id(layer):
    algorithm, _, value = layer["digest"].partition(":")
    if algorithm != "sha256" or not HEX.fullmatch(value):
        raise ValueError("Invalid layer ID")
    return value


def signed_catalog(raw, public, read_blob):
    manifest = decode(raw)
    first = manifest["layers"][0]
    name = blob_id(first)
    if not 0 < first["size"] <= MAX_ENVELOPE:
        raise ValueError("Invalid envelope length")
    envelope = read_blob(name)
    if digest(envelope) != name:
        raise ValueError("Envelope digest mismatch")
    catalog = verify(public, envelope)
    # Every transmitted blob, including title annotations, must be accounted for by
    # the signed layout, not simply be an unsigned extra layer of a local manifest.
    if raw != manifest_for(envelope, catalog):
        raise ValueError("Manifest differs from the signed package list")
    return catalog


def read_signed(raw, public, read_blob):
    return signed_catalog(raw, public, read_blob)["serial"]


def checked_layout(folder, public):
    blobs = folder / "blobs/sha256"
    manifest = (folder / "stable.json").read_bytes()
    if len(manifest) > MAX_MANIFEST:
        raise ValueError("Manifest too large")
    serial = read_signed(manifest, public, lambda h: (blobs / h).read_bytes())
    parsed = decode(manifest)
    files = []
    for layer in [parsed["config"], *parsed["layers"]]:
        name = blob_id(layer)
        path = blobs / name
        with path.open("rb") as f:
            if path.stat().st_size != layer["size"] or file_digest(f, "sha256").hexdigest() != name:
                raise ValueError(f"Modified local blob {name}")
        files.append(path)
    return serial, manifest, files


class Registry:
    def __init__(self, session, repo, token=None):
        check_repo(repo)
        self.session = session
        self.repo, self.token = repo, token
        self.url = f"{BASE}/v2/{repo}/"
        self.bearer = None

    def authorize(self):
        # Public client uses the identical protocol, but with pull-only anonymous auth.
        permissions = "pull,push" if self.token else "pull"
        params = {"service": "cnb-registry", "scope": f"repository:{self.repo}:{permissions}"}
        auth = ("cnb", self.token) if self.token else None
        with self.session.get(BASE + "/service/token", params=params, auth=auth, timeout=(8, 20),
                              allow_redirects=False) as response:
            if response.status_code != 200:
                raise RuntimeError(f"CNB authentication failed: HTTP {response.status_code}")
            data = response.json()
            self.bearer = data.get("token") or data.get("access_token")
            if not self.bearer:
                raise RuntimeError("CNB did not issue a registry token")

    def request(self, method, path, expected, *, body=None, media=DATA, params=None, limit=0):
        url = urljoin(self.url, path)
        if not url.startswith(self.url) or urlsplit(url).fragment:
            raise ValueError("Unexpected CNB upload location; refusing to send credentials")
        for attempt in range(2):
            if not self.bearer:
                self.authorize()
            headers = {"Authorization": "Bearer " + self.bearer, "Accept": MANIFEST if
                       path.startswith("manifests/") else "*/*"}
            if body is not None:
                headers["Content-Type"] = media
                if hasattr(body, "seek"):
                    body.seek(0)
            with self.session.request(method, url, headers=headers, timeout=(15, 300), params=params,
                                      data=body, stream=True, allow_redirects=False) as result:
                status = result.status_code
                if status == 401 and not attempt:
                    self.bearer = None
                    continue
                if status not in expected:
                    hint = " Check CNB_TOKEN and public read permissions." if status in (401, 403) else ""
                    raise RuntimeError(f"CNB {method} failed: HTTP {status}.{hint}")
                if method == "POST":
                    return result.headers["Location"]
                if method == "GET" and status == 200:
                    data = bytearray()
                    for chunk in result.iter_content(65536):
                        data.extend(chunk)
                        if len(data) > limit:
                            raise ValueError("Oversized registry response")
                    return bytes(data)
                return status

    def manifest(self, tag):
        result = self.request("GET", "manifests/" + tag, (200, 404), limit=MAX_MANIFEST)
        return None if result == 404 else result

    def envelope(self, name):
        return self.request("GET", "blobs/sha256:" + name, (200,), limit=MAX_ENVELOPE)

    def upload(self, path):
        name = "sha256:" + path.name
        for attempt in range(3):
            try:
                if self.request("HEAD", "blobs/" + name, (200, 404)) == 200:
                    return 0
                location = self.request("POST", "blobs/uploads/", (202,))
                with path.open("rb") as f:
                    self.request("PUT", location, (201,), body=f, params={"digest": name})
                return path.stat().st_size
            except (requests.Timeout, requests.ConnectionError):
                if attempt == 2:
                    raise
                time.sleep(2**attempt)

    def tag(self, tag, raw):
        self.request("PUT", "manifests/" + tag, (201,), media=MANIFEST, body=raw)
        if self.manifest(tag) != raw:
            raise RuntimeError(f"CNB did not return the published {tag} manifest")


def publish(registry, reader, serial, manifest, files, public, *, before_stable=None):
    tag = f"v{serial}"

    def check_stable():
        current = registry.manifest("stable")
        if current == manifest:
            return True
        if current is not None and read_signed(current, public, registry.envelope) >= serial:
            raise ValueError("Refusing to regress stable or replace another release with the same serial")
        return False

    def check_version():
        current = registry.manifest(tag)
        if current is not None and current != manifest:
            raise ValueError(f"Version tag {tag} already belongs to another release")
        return current is not None

    check_stable()
    if not check_version():
        sent = 0
        for i, file in enumerate(files, 1):
            sent += registry.upload(file)
            print(f"CNB: {i}/{len(files)} blobs | {sent:,} new bytes", flush=True)
        if not check_version():
            registry.tag(tag, manifest)
    # Do not promote a build that our anonymous, no-invite players cannot fetch.
    if reader.manifest(tag) != manifest or read_signed(manifest, public, reader.envelope) != serial:
        raise RuntimeError("Anonymous version check failed, check public visibility before promoting stable")
    if before_stable is not None:
        before_stable()
    if not check_stable():
        registry.tag("stable", manifest)
    if reader.manifest("stable") != manifest:
        raise RuntimeError("Anonymous stable check failed; check visibility and retry this same layout")
    print(f"Published and checked anonymously: {registry.repo}:stable ({tag})")


def push(folder, repo, public, token):
    check_repo(repo)
    if not token or not token.strip():
        raise ValueError("A publisher CNB token is required")
    serial, manifest, files = checked_layout(folder, public)
    with requests.Session() as writer, requests.Session() as reader:
        writer.trust_env = reader.trust_env = False
        try:
            publish(Registry(writer, repo, token), Registry(reader, repo), serial, manifest, files, public)
        except requests.RequestException as exc:
            # Exceptions may include signed upload URLs, headers or authentication details.
            raise RuntimeError(f"CNB request failed ({type(exc).__name__}); retry this same layout") from None
