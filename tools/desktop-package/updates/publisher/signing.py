"""Update identity: current Windows user's DPAPI + P-256 signatures for CNG."""
from base64 import b64decode, b64encode
import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import re

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils

ROOT = Path(__file__).resolve().parents[4]
PRODUCT = "project-empire-win64"
MAX_ENVELOPE = 16 * 1024**2


def encode(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False, sort_keys=True).encode("utf-8")


def decode(data):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("JSON contains duplicate keys")
        return result
    return json.loads(data.decode("utf-8"), object_pairs_hook=unique)


class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.c_void_p)]


def dpapi(data, protect):
    """Only open with the same Windows account, no system-wide key or UI."""
    crypt = ctypes.WinDLL("crypt32", use_last_error=True)
    call = crypt.CryptProtectData if protect else crypt.CryptUnprotectData
    buf = ctypes.create_string_buffer(data)
    src, dst = Blob(len(data), ctypes.addressof(buf)), Blob()
    if not call(ctypes.byref(src), None, None, None, None, 1, ctypes.byref(dst)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(dst.data, dst.size)
    finally:
        ctypes.memset(dst.data, 0, dst.size)
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(dst.data))


def check_key_path(path):
    resolved = path.resolve()
    if resolved.is_relative_to(ROOT) and not resolved.is_relative_to(ROOT / "tmp/cnb-updates/_scratch"):
        raise ValueError("Keep the publishing key outside the checkout, e.g. under %LOCALAPPDATA%")


def load_private(path):
    check_key_path(path)
    key = serialization.load_der_private_key(dpapi(path.read_bytes(), False), password=None)
    if not isinstance(key, ec.EllipticCurvePrivateKey) or not isinstance(key.curve, ec.SECP256R1):
        raise ValueError("Expected a P-256 signing key")
    return key


def init(key, public):
    check_key_path(key)
    if key.resolve() == public.resolve():
        raise ValueError("Choose different paths for key and public key")
    if not key.exists():
        if public.exists():
            raise ValueError("An existing public key requires its original signing key")
        key.parent.mkdir(exist_ok=True, parents=True)
        private = ec.generate_private_key(ec.SECP256R1())
        der = private.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
                                    serialization.NoEncryption())
        with key.open("xb") as f:
            f.write(dpapi(der, True))
    pub = load_private(key).public_key()
    data = pub.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    public.parent.mkdir(exist_ok=True, parents=True)
    if public.exists():
        if public.read_bytes() != data:
            raise ValueError("Public key mismatch. Do not replace the key already pinned in player launchers.")
    else:
        with public.open("xb") as f:
            f.write(data)
    print(f"Publisher ready. Public key: {public}")


def check_header(serial, version, notes):
    if type(serial) is not int or not 0 < serial <= 2147483647:
        raise ValueError("serial must be a positive signed 32-bit integer")
    if not re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z.+_-]{0,47}", version):
        raise ValueError("Invalid release version")
    if len(notes.encode("utf-16-le")) > 800 or "\0" in notes:
        raise ValueError("Notes must fit in 400 UTF-16 code units without NUL")


def sign(key, payload):
    msg = encode(payload)
    # RFC 6979 deterministic signatures keep interrupted pushes byte-identical on retry.
    der = key.sign(msg, ec.ECDSA(hashes.SHA256(), deterministic_signing=True))
    r, s = utils.decode_dss_signature(der)
    raw = r.to_bytes(32, "big") + s.to_bytes(32, "big")
    envelope = encode({"payload": b64encode(msg).decode(), "signature": b64encode(raw).decode()})
    if len(envelope) > MAX_ENVELOPE:
        raise ValueError("Signed catalog exceeds 16 MiB")
    return envelope


def verify(public, envelope):
    obj = decode(envelope)
    msg = b64decode(obj["payload"], validate=True)
    raw = b64decode(obj["signature"], validate=True)
    if len(raw) != 64:
        raise ValueError("Wrong P-256 signature size")
    der = utils.encode_dss_signature(int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big"))
    key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), public)
    key.verify(der, msg, ec.ECDSA(hashes.SHA256()))
    payload = decode(msg)
    if payload["schema"] != 1 or payload["product"] != PRODUCT:
        raise ValueError("Wrong signed product or schema")
    check_header(payload["serial"], payload["version"], payload["notes"])
    return payload
