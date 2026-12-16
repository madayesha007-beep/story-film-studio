"""API keys at rest: Windows DPAPI (CryptProtectData, bound to the Windows user account).

Stored as "dpapi:<base64>". On other systems (development, CI) keys are stored as "plain:<base64>", which is only
obfuscation; the Windows app always uses DPAPI. Keys are never written to logs.
"""

from __future__ import annotations

import base64
import os

PREFIX_DPAPI = "dpapi:"
PREFIX_PLAIN = "plain:"
SECRET_KEYS = ("api_key", "gemini_key", "elevenlabs_key")


def _dpapi(data: bytes, encrypt: bool) -> bytes:
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    buf = ctypes.create_string_buffer(data, len(data))
    inp = BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    out = BLOB()
    entropy_raw = b"StoryFilmStudio"
    ebuf = ctypes.create_string_buffer(entropy_raw, len(entropy_raw))
    ent = BLOB(len(entropy_raw), ctypes.cast(ebuf, ctypes.POINTER(ctypes.c_char)))
    fn = crypt32.CryptProtectData if encrypt else crypt32.CryptUnprotectData
    ok = fn(ctypes.byref(inp), None, ctypes.byref(ent), None, None, 0x01, ctypes.byref(out))  # UI_FORBIDDEN
    if not ok:
        raise OSError("DPAPI failed")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        kernel32.LocalFree(out.pbData)


def protect(value: str) -> str:
    if not value:
        return ""
    raw = value.encode("utf-8")
    if os.name == "nt":
        try:
            return PREFIX_DPAPI + base64.b64encode(_dpapi(raw, True)).decode()
        except OSError:
            pass
    return PREFIX_PLAIN + base64.b64encode(raw).decode()


def reveal(stored: str) -> str:
    """Decrypt a stored value. Plain text from older versions is returned as is (and re-encrypted on next save)."""
    if not stored:
        return ""
    try:
        if stored.startswith(PREFIX_DPAPI):
            return _dpapi(base64.b64decode(stored[len(PREFIX_DPAPI) :]), False).decode("utf-8")
        if stored.startswith(PREFIX_PLAIN):
            return base64.b64decode(stored[len(PREFIX_PLAIN) :]).decode("utf-8")
    except Exception:
        return ""  # e.g. settings copied from another Windows account: the user enters the key again
    return stored
