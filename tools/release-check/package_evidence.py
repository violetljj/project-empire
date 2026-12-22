"""Compare each actual byte with the shipped inventory, not the authoring tree.

Versions and file records help reproduce one build. They are not signatures,
license determinations or audits of copyright ownership.
"""
from collections import Counter
import hashlib
import json
import re

from release_support import SUPPORT, BOOT, VERSION, LIST

HEX = re.compile(r"[0-9a-f]{64}")
COMMIT = re.compile(r"[0-9a-f]{40}")
STATUSES = {"runtime_only","incomplete","unmapped","build_record","notice_record","source_record"}


def describe(files, read):
    sizes = {name:size for name,size,_ in files}
    if not SUPPORT.intersection(sizes):
        return None  # The old --check and --smoke still identify legacy layouts honestly.
    if not SUPPORT.issubset(sizes):
        raise ValueError("Incomplete portable support files: " + str(sorted(SUPPORT - sizes.keys())))
    if sizes[VERSION] > 512*1024 or sizes[LIST] > 32*1024*1024:
        raise ValueError("Unexpectedly large portable manifest")
    meta = json.loads(read(VERSION))
    data = read(LIST)
    index = json.loads(data)
    if (not isinstance(meta,dict) or not isinstance(index,dict)
            or meta.get("schema")!=1 or index.get("schema")!=1
            or type(meta.get("dirty")) is not bool or not COMMIT.fullmatch(str(meta.get("revision")))
            or not HEX.fullmatch(str(meta.get("sourceSha256")))
            or meta.get("payloadSha256")!=hashlib.sha256(data).hexdigest()):
        raise ValueError("Wrong build or payload fingerprint")
    rows = index.get("items")
    if (not isinstance(rows,dict) or set(rows) != sizes.keys()-{LIST,VERSION}
            or len(rows)!=meta.get("files") or set(index.get("excludes",[]))!={LIST,VERSION}):
        raise ValueError("Package members and inventory do not agree")
    boot = {name:size for name,size in sizes.items() if name in BOOT or name.startswith("hud/")}
    if boot!=meta.get("startup") or not BOOT.issubset(boot):
        raise ValueError("The startup inventory is incomplete")
    for name,entry in rows.items():
        if (not isinstance(entry,dict) or entry.get("bytes")!=sizes[name] or sizes[name]<=0
                or not HEX.fullmatch(str(entry.get("sha256"))) or entry.get("status") not in STATUSES):
            raise ValueError(f"Missing digest or provenance for {name}")
        for field in ("source","record"):
            values=entry.get(field)
            values=values if isinstance(values,list) else [values]
            if not values:
                raise ValueError(f"Missing source or record for {name}")
            for item in values:
                if item is None and field=="record":
                    continue
                if not isinstance(item,str):
                    raise ValueError(f"Missing source for {name}")
                if field=="source" and re.fullmatch(r"git:blob:[0-9a-f]{40}",item):
                    continue
                if ("\\" in item or ":" in item or any(p in ("",".","..") for p in item.split("/"))
                        or (item.startswith("relay/") and item not in rows)):
                    raise ValueError(f"Nonportable source pointer for {name}")
    if rows["empire-client.exe"]["sha256"] != meta.get("executableSha256"):
        raise ValueError("Mismatched executable identifier")
    counts = dict(Counter(item["status"] for item in rows.values()))
    if counts != index.get("counts"):
        raise ValueError("Unreconciled provenance totals")
    return dict(versions=meta, items=rows, counts=counts)


def copy_member(reader, writer, name, entry):
    # ZIP64, verify member CRC on EOF and SHA-256 on this very same stream.
    digest = hashlib.sha256() if entry is not None else None
    while chunk := reader.read(1024*1024):
        if writer is not None:
            writer.write(chunk)
        if digest:
            digest.update(chunk)
    if digest and digest.hexdigest() != entry["sha256"]:
        raise ValueError("File does not match its SHA-256: "+name)
