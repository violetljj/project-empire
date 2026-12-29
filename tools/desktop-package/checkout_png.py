"""Resolve development PNGs without treating the local index as a deployment list."""
from functools import cache, cached_property
import hashlib
import json
import re
import stat


ASSETS = "crates/empire-client/assets/"
GEN = "packages/assets-gen/"
AUTHOR = GEN + "blender/v2/authoring/"
TERRAIN = GEN + "materials/"
INDEX = ASSETS + ".desktop-cache/checkout-png.json"
RESYNC = "Run pnpm assets:desktop to resync this checkout."


def source_name(name):
    # Only these converter outputs are byte-for-byte copies. No path in a
    # JSON value, absolute or relative, can choose which master gets opened.
    if re.fullmatch(r"vat/v2_[a-z0-9_]+/(positions|normals)\.png", name):
        return AUTHOR + "desktop/" + name
    match = re.fullmatch(r"materials/(trims/)?([a-z0-9_]+)/([a-z_]+\.png)", name)
    if match and match[2] != "previews" and match[3] not in ("preview.png", "review.png"):
        return TERRAIN + (match[1] or "shared/") + match[2] + "/" + match[3]
    return None


def reject_link(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"Not packaging a linked or redirected source: {path}")
    return info


def _inspect(root, relative, *, runtime=False, directory=reject_link):
    # The hidden index and authoring tree are outside package.add_tree's walk.
    path = root
    try:
        directory(path)
        *parents, leaf = relative.split("/")
        for part in parents:
            path /= part
            directory(path)
        info = reject_link(path / leaf)
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode) or (not runtime and info.st_nlink > 1):
        raise ValueError(f"Expected a regular, unlinked checkout file: {relative}")
    return info


class CheckoutPng:
    def __init__(self, root):
        self.root = root
        self.verified = {}

    @cached_property
    def index(self):
        info = _inspect(self.root, INDEX)
        if info is None:
            return {}, None
        raw = (self.root / INDEX).read_bytes()
        try:
            doc = json.loads(raw)
        except ValueError as exc:
            raise ValueError(f"Invalid {INDEX}. {RESYNC}") from exc
        if (not isinstance(doc, dict) or type(doc.get("version")) is not int or doc["version"] != 1
                or not isinstance(doc.get("files"), dict)):
            raise ValueError(f"Unsupported {INDEX}. {RESYNC}")
        return doc["files"], (INDEX, info, hashlib.sha256(raw).digest())

    def _entry(self, name, directory=reject_link):
        source = source_name(name)
        if not source or _inspect(self.root, ASSETS + name, runtime=True, directory=directory):
            return None
        files, _ = self.index
        if name not in files:
            return None
        row = files[name]
        if (not isinstance(row, dict) or type(row.get("bytes")) is not int or row["bytes"] <= 0
                or not isinstance(row.get("mtimeNs"), str) or not re.fullmatch("[0-9]+", row["mtimeNs"])
                or not isinstance(row.get("sha256"), str) or not re.fullmatch("[a-f0-9]{64}", row["sha256"])):
            raise ValueError(f"Invalid checkout PNG record: {name}. {RESYNC}")
        info = _inspect(self.root, source, directory=directory)
        if info is None:
            raise ValueError(f"Missing checkout PNG source: {source}. {RESYNC}")
        return source, info, row

    def fallback(self, name):
        entry = self._entry(name)
        if not entry:
            return None
        source, info, row = entry
        path = self.root / source
        stamp = (info.st_ino, info.st_size, info.st_mtime_ns)
        # Packed VAT layers and all their shared pages cite the same PNG.
        # Never use the recorded mtime as evidence of content identity.
        if self.verified.get(name) != stamp:
            if info.st_size != row["bytes"]:
                raise ValueError(f"Checkout PNG source changed: {name}. {RESYNC}")
            with path.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            after = reject_link(path)
            if digest != row["sha256"] or stamp != (after.st_ino, after.st_size, after.st_mtime_ns):
                raise ValueError(f"Checkout PNG source changed: {name}. {RESYNC}")
            self.verified[name] = stamp
        return path

    def fingerprints(self):
        """QA only: include the small index's contents, but just stat the active masters."""
        files, index = self.index
        if index is not None:
            yield index
        # Cache shared parents only within one QA scan. Every leaf is still
        # inspected, and the packager always rechecks the full chain.
        directory = cache(reject_link)
        for name in sorted(files):
            if entry := self._entry(name, directory):
                source, info, _ = entry
                yield source, info, b""
