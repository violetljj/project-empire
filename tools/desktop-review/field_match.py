"""Replayable, live CPU/GPU load: real opening or a verified local lab image."""
from hashlib import file_digest
import math
from pathlib import Path
import re


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def validate(options):
    image, seat = options.checkpoint, options.seat
    if options.case != "match" and (image or options.focus or seat is not None):
        raise ValueError("--checkpoint, --focus and --seat require match")
    if image:
        if Path(image).suffix != ".empire-lab" or not Path(image).is_file():
            raise ValueError("use an offline .empire-lab snapshot, not a player save")
        if options.motion == "orders":
            raise ValueError("lab snapshots are observer trials, not order fixtures")
    elif seat is not None:
        raise ValueError("--seat requires --checkpoint")
    if options.focus is not None:
        parts = options.focus.split(",")
        if len(parts) != 2 or any(not math.isfinite(float(x)) for x in parts):
            raise ValueError("--focus needs two finite coordinates: x,z")


class Match:
    def __init__(self, o, registry, env):
        self.anchor = None
        self.attached = None
        self.resumed = False
        self.image = Path(o.checkpoint).resolve(strict=True) if o.checkpoint else None
        self.seat = o.seat if self.image else 0
        self.identity = dict(registry=digest(registry), focus=o.focus)
        env.extend(["EMPIRE_AI=on", "EMPIRE_SPEED=1"])
        if o.focus:
            env.append("EMPIRE_LAB_FOCUS="+o.focus)
        if self.image:
            self.identity.update(image=digest(self.image))
            env.extend(["EMPIRE_CONTENT_REGISTRY="+str(registry), "EMPIRE_OBSERVE=1",
                        "EMPIRE_MATCH_CONFIG="+str(self.image)])
            if self.seat is not None:
                env.append(f"EMPIRE_LAB_PLAYER={self.seat}")
        else:
            env.extend(["EMPIRE_MAP_SKELETON=blackwood_pass", "EMPIRE_MAP_SEED=1221",
                        "EMPIRE_MAP_SEATS=2", "EMPIRE_MAP_CIVS=aegis_kingdom,random"])

    def sample(self, row, resume):
        if self.seat is None:
            self.seat = row["viewPlayerId"]
        if row["viewPlayerId"] != self.seat or row["matchEnded"] or row["speed"] != 1:
            raise ValueError("seat, result or speed changed in a live trial")
        if self.image:
            if not row["observing"] or row["aiSeats"] != row["seats"]:
                raise ValueError("expected an autonomous checkpoint")
            if self.anchor is None:
                if not row["paused"]:
                    raise ValueError("checkpoint did not open paused")
                self.anchor = row["tick"]
                self.attached = row["unixUs"]
            if not self.resumed and (not row["paused"] or self.anchor != row["tick"]):
                raise ValueError("snapshot advanced before observer resume")
            if not self.resumed and row["unixUs"]-self.attached >= 4_000_000:
                resume()
                self.resumed = True
        elif (row["map"], row["seed"], row["seats"], row["aiSeats"], row["observing"]) != (
                "blackwood_pass", 1221, 2, 1, False):
            raise ValueError("expected the Blackwood opening with a live opponent")
        # After a resume the tick can already be in the tens of thousands.
        # Allow the stage and shaders to warm up before sampling.
        return (self.anchor or 0) + 140

    def receipt(self, samples, log):
        if self.image:
            ready = re.findall(r"EMPIRE_LAB_READY tick=(\d+) hash=(\d+)", log)
            if len(ready) != 1 or int(ready[0][0]) != self.anchor or not self.resumed:
                raise ValueError("checkpoint fingerprint not confirmed")
            if digest(self.image) != self.identity["image"]:
                raise ValueError("checkpoint changed during trial")
            self.identity.update(tick=self.anchor, imageState=int(ready[0][1]))
        entry = samples[0]
        return dict(**self.identity, **{k: entry[k] for k in
                   ("mapId", "seed", "seats", "teams", "aiSeats", "viewPlayerId", "observing")})
