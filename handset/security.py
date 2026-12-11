# SPDX-License-Identifier: GPL-3.0-only
"""Who may talk to Pane's local servers.

Binding to 127.0.0.1 keeps other computers out, but not web pages: a browser
will send a request from any site to a loopback address. Every request to Pane
must therefore name Pane's own address in ``Host`` (which defeats DNS
rebinding), carry no foreign ``Origin`` (which defeats cross-site requests),
and, for anything beyond the static page, present this launch's session cookie.

The cookie is set once per window through a one-time bootstrap link that Pane
opens itself. Other Windows users cannot read it. Malware running as the same
Windows user is out of scope: it can already do whatever the user can.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import threading
import time
from http.cookies import CookieError, SimpleCookie

COOKIE_NAME = "pane_session"
BOOTSTRAP_PATH = "/bootstrap"
ISSUE_PATH = "/api/bootstrap"
NONCE_HEADER = "X-Pane-Nonce"
PROOF_HEADER = "X-Pane-Proof"
BOOTSTRAP_TTL = 120.0

# Fresh for every launch: a restart signs every old window out.
SESSION_SECRET = secrets.token_urlsafe(32)
# Lets a second copy of Pane ask the running one for a window. Kept in a file
# under the user's own %LOCALAPPDATA%, never sent to a browser.
LAUNCH_KEY = secrets.token_urlsafe(32)
# HTTP Basic password for the pymobiledevice3 screen server on 8766.
UPSTREAM_PASSWORD = secrets.token_urlsafe(32)

_BOOTSTRAP: dict[str, float] = {}
_BOOTSTRAP_LOCK = threading.Lock()
_SEEN_NONCES: dict[str, float] = {}
_NONCE_TTL = 300.0

LOOPBACK_NAMES = ("127.0.0.1", "localhost")


def allowed_hosts(port: int) -> frozenset[str]:
    return frozenset(f"{name}:{port}" for name in LOOPBACK_NAMES)


def allowed_origins(port: int) -> frozenset[str]:
    return frozenset(f"http://{host}" for host in allowed_hosts(port))


def host_ok(values: list[str], port: int) -> bool:
    """Exactly one Host header, naming this server."""
    return len(values) == 1 and values[0].strip().lower() in allowed_hosts(port)


def origin_ok(values: list[str], port: int) -> bool:
    """No Origin, or exactly one naming this server. ``null`` is refused."""
    if not values:
        return True
    return len(values) == 1 and values[0].strip().lower() in allowed_origins(port)


def fetch_site_ok(values: list[str]) -> bool:
    """Sec-Fetch-Site, when a browser sends it, must not say cross-site.

    ``same-site`` is refused too: another port on 127.0.0.1 is the same site.
    """
    if not values:
        return True
    return len(values) == 1 and values[0].strip().lower() in {"same-origin", "none"}


def session_ok(cookie_headers: list[str]) -> bool:
    for header in cookie_headers:
        jar = SimpleCookie()
        try:
            jar.load(header)
        except CookieError:
            continue
        morsel = jar.get(COOKIE_NAME)
        if morsel is not None and hmac.compare_digest(morsel.value.encode(), SESSION_SECRET.encode()):
            return True
    return False


def session_cookie() -> str:
    # No Secure flag: the page is plain http on loopback. No Max-Age: it ends
    # with the browser session, and a new launch replaces the secret anyway.
    return f"{COOKIE_NAME}={SESSION_SECRET}; Path=/; HttpOnly; SameSite=Strict"


def launch_proof(key: str, role: str, *parts: str) -> str:
    """HMAC that proves knowledge of the launch key without sending it.

    A second copy of Pane and the running copy each prove themselves to the
    other, so neither hands the key, or a window, to a program squatting on
    Pane's port.
    """
    message = "|".join((role, *parts)).encode()
    return hmac.new(key.encode(), message, hashlib.sha256).hexdigest()


def client_proof_ok(nonce: str | None, proof: str | None, port: int) -> bool:
    """Check a second copy's request; each nonce works once."""
    if not nonce or not proof or not 16 <= len(nonce) <= 128:
        return False
    expected = launch_proof(LAUNCH_KEY, "client", nonce, str(port))
    if not hmac.compare_digest(proof.encode(), expected.encode()):
        return False
    now = time.monotonic()
    with _BOOTSTRAP_LOCK:
        for stale in [key for key, seen in _SEEN_NONCES.items() if seen + _NONCE_TTL < now]:
            del _SEEN_NONCES[stale]
        if nonce in _SEEN_NONCES:
            return False
        _SEEN_NONCES[nonce] = now
    return True


def issue_bootstrap(ttl: float = BOOTSTRAP_TTL) -> str:
    """A single-use token that turns into the session cookie when opened."""
    token = secrets.token_urlsafe(32)
    now = time.monotonic()
    with _BOOTSTRAP_LOCK:
        for stale in [key for key, expiry in _BOOTSTRAP.items() if expiry < now]:
            del _BOOTSTRAP[stale]
        _BOOTSTRAP[token] = now + ttl
    return token


def consume_bootstrap(token: str | None) -> bool:
    if not token:
        return False
    with _BOOTSTRAP_LOCK:
        expiry = _BOOTSTRAP.pop(token, None)
    return expiry is not None and expiry >= time.monotonic()


def bootstrap_url(host: str, port: int, token: str) -> str:
    return f"http://{host}:{port}{BOOTSTRAP_PATH}?t={token}"


def upstream_authorization() -> str:
    """The Authorization header value the screen server on 8766 expects."""
    raw = f"pane:{UPSTREAM_PASSWORD}".encode()
    return "Basic " + base64.b64encode(raw).decode("ascii")
