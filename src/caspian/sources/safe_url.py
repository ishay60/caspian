"""Which addresses the server may fetch on a visitor's behalf.

/api/fetch-sheet takes a URL from the visitor. It used to pick the site by
substring ("tab4u" anywhere in the URL), so ``http://169.254.169.254/?tab4u``
or ``http://localhost:8080/x?ultimate-guitar`` made the server fetch any
address it can reach (SSRF, found 2026-12-14). Now the URL must name one of
the chord sites by its host, over http(s), on the default port, with no
user:password part; and every redirect is checked the same way before it is
followed (see ``guard_redirects``), since an allowed page could redirect
anywhere.

OWASP's guidance for this case is an allowlist of hosts, not a blocklist of
private addresses:
https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
"""

from __future__ import annotations

import urllib.parse

import httpx

ULTIMATE_GUITAR = "ultimate-guitar.com"
TAB4U = "tab4u.com"
ALLOWED_SITES = (ULTIMATE_GUITAR, TAB4U)


class UnsafeUrlError(ValueError):
    """A URL the server must not fetch."""


def site_of(url: str) -> str | None:
    """The allowed site (ULTIMATE_GUITAR or TAB4U) a URL belongs to, or None.

    None for anything else: another host, a look-alike host
    (``tab4u.com.evil.example``), a user:password part, another port or
    scheme, or an unparsable URL.
    """
    if not isinstance(url, str) or len(url) > 2000:
        return None
    # Control characters and backslashes are read differently by different URL
    # parsers (WHATWG treats "\" like "/"), the classic way past a host check.
    if any(ord(c) < 0x21 or c == "\\" for c in url):
        return None
    try:
        parts = urllib.parse.urlsplit(url)
        port = parts.port
    except ValueError:
        return None
    if parts.scheme not in ("http", "https"):
        return None
    if parts.username is not None or parts.password is not None or "@" in parts.netloc:
        return None
    if port is not None and port != {"http": 80, "https": 443}[parts.scheme]:
        return None
    host = (parts.hostname or "").rstrip(".").lower()
    for site in ALLOWED_SITES:
        if host == site or host.endswith("." + site):
            return site
    return None


def require_site(url: str) -> str:
    site = site_of(url)
    if site is None:
        raise UnsafeUrlError("Only Ultimate Guitar and Tab4u song pages can be opened.")
    return site


async def _check_request(request: httpx.Request) -> None:
    # Runs before every request the client sends, redirects included.
    require_site(str(request.url))


def guard_redirects() -> dict:
    """httpx ``event_hooks`` that refuse any request (a redirect too) off the allowed sites."""
    return {"request": [_check_request]}
