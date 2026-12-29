"""Pin the optional social endpoint to one WSS path, never a player-provided URL."""
import os
from pathlib import Path
import re

MARKER = '<meta name="empire-friends" content="">'
POLICY = """connect-src 'self'">"""
ENDPOINT = re.compile(r"wss://(?=.{1,253}/)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}/mp/friends")


def configured_lobby(data, endpoint):
    if not endpoint:
        return data
    if not ENDPOINT.fullmatch(endpoint):
        raise ValueError("Expected a plain lowercase wss://host/mp/friends without credentials or queries")
    text = data.decode("utf8")
    if text.count(MARKER) != 1 or text.count(POLICY) != 1:
        raise ValueError("Expected the unconfigured lobby and its local-only connect policy")
    return text.replace(MARKER, f'<meta name="empire-friends" content="{endpoint}">').replace(
        POLICY, f"""connect-src 'self' {endpoint}">""").encode("utf8")


def configure(path):
    if not path.is_file():
        return
    data = path.read_bytes()
    if MARKER.encode() not in data:
        return
    endpoint = os.environ.get("EMPIRE_FRIENDS_URL")
    if endpoint is None and os.environ.get("LOCALAPPDATA"):
        config = Path(os.environ["LOCALAPPDATA"]) / "ProjectEmpirePublisher" / "friends.txt"
        if config.is_file():
            endpoint = config.read_text(encoding="utf-8-sig").strip()
    if endpoint:
        path.write_bytes(configured_lobby(data, endpoint))
