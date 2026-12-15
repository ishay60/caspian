"""Security regression tests (review of 14 Dec 2026, after the path-traversal hole).

Each test names the attack it keeps out. They run in CI on every pull request.
"""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient

from caspian import api
from caspian.auth import JsonFileUserRepository
from caspian.auth.models import UserDocument
from caspian.db import JsonFileSongRepository
from caspian.db.ids import BadIdError, safe_id
from caspian.sources import safe_url
from caspian.sources.safe_url import TAB4U, ULTIMATE_GUITAR, site_of


@pytest.fixture
def client(tmp_path, monkeypatch):
    """The app serving a small fake build, next to files it must never serve."""
    dist = tmp_path / "srv" / "frontend" / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>Caspian</title>")
    (dist / "icon.png").write_bytes(b"png")
    (tmp_path / "srv" / "pyproject.toml").write_text("[project]")
    (tmp_path / "srv" / "frontend" / "secret.txt").write_text("PATH=/secret")
    monkeypatch.setattr(api, "_FRONTEND_DIST", dist)
    return TestClient(api.app)


def test_build_files_are_still_served(client):
    assert client.get("/icon.png").content == b"png"
    assert "Caspian" in client.get("/some/app/route").text


# --- Path traversal: no URL may read a file outside the built frontend ---

TRAVERSALS = [
    "/..%2f..%2f..%2fetc%2fpasswd",
    "/%2e%2e%2f%2e%2e%2f%2e%2e%2fetc%2fpasswd",
    "/..%2f..%2f..%2fproc%2fself%2fenviron",
    "/%2e%2e/%2e%2e/%2e%2e/proc/self/environ",
    "/..%252f..%252fetc%252fpasswd",
    "/..%5c..%5c..%5cetc%5cpasswd",
    "/%c0%ae%c0%ae/%c0%ae%c0%ae/etc/passwd",
    "/assets/..%2f..%2f..%2fetc%2fpasswd",
    "/assets/%2e%2e/%2e%2e/%2e%2e/etc/passwd",
    "/..%2f.data%2fusers",
    "/..%2f..%2fpyproject.toml",
    "/..%2f..%2fsrc%2fcaspian%2fapi.py",
    "/..%2f..%2fpyproject.toml",
    "/..%2fsecret.txt",
    "/%2e%2e/secret.txt",
    "/../secret.txt",
]


@pytest.mark.parametrize("path", TRAVERSALS)
def test_no_file_outside_the_build_is_served(client, path):
    r = client.get(path)
    body = r.text
    assert "root:" not in body and "PATH=" not in body
    assert "[project]" not in body and "def fetch_sheet" not in body
    assert "password_hash" not in body
    # Anything not a build file gets the app page (or a 404), never another file.
    assert r.status_code == 404 or "<title>Caspian</title>" in body


def test_spa_file_stays_inside_the_build(tmp_path):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "app.js").write_text("ok")
    (tmp_path / "secret.txt").write_text("secret")
    assert api.spa_file(dist, "app.js") == (dist / "app.js").resolve()
    for p in ("../secret.txt", "..\\secret.txt", "/etc/passwd", "./../secret.txt", "a/../../secret.txt"):
        assert api.spa_file(dist, p) is None, p


# --- SSRF: /api/fetch-sheet fetches only the chord sites ---

ALLOWED = [
    ("https://tabs.ultimate-guitar.com/tab/the-beatles/let-it-be-chords-17427", ULTIMATE_GUITAR),
    ("https://www.ultimate-guitar.com/tab/x", ULTIMATE_GUITAR),
    ("https://www.tab4u.com/tabs/songs/1234_x.html", TAB4U),
    ("https://tab4u.com/tabs/songs/1234_x.html", TAB4U),
    ("http://www.tab4u.com/tabs/songs/1234_x.html", TAB4U),
    ("https://www.tab4u.com:443/tabs/songs/1.html", TAB4U),
]

REFUSED = [
    "http://169.254.169.254/latest/meta-data/?tab4u",
    "http://localhost:8080/api/auth/me?x=ultimate-guitar",
    "http://127.0.0.1/tab4u",
    "http://[::1]/tab4u",
    "http://[fdaa::3]:4280/v1/apps?ultimate-guitar.com",
    "http://_api.internal:4280/tab4u.com",
    "https://tab4u.com.evil.example/x",
    "https://evil-tab4u.com/x",
    "https://evil.example/tabs.ultimate-guitar.com/x",
    "https://tab4u.com@evil.example/x",
    "https://user:pw@www.tab4u.com/x",
    "https://www.tab4u.com:8443/x",
    "https://evil.example\\@www.tab4u.com/x",
    "https://www.tab4u.com\t.evil.example/x",
    "file:///etc/passwd#tab4u.com",
    "gopher://www.tab4u.com/x",
    "ftp://www.tab4u.com/x",
    "//www.tab4u.com/x",
    "tab4u.com/x",
    "",
    "https://" + "a" * 3000 + ".tab4u.com/",
]


@pytest.mark.parametrize("url,site", ALLOWED)
def test_chord_site_urls_are_allowed(url, site):
    assert site_of(url) == site


@pytest.mark.parametrize("url", REFUSED)
def test_other_addresses_are_refused(url):
    assert site_of(url) is None


@pytest.mark.parametrize("url", REFUSED[:8])
def test_fetch_sheet_never_fetches_other_addresses(client, monkeypatch, url):
    fetched = []

    async def spy(self, request, *a, **k):
        fetched.append(str(request.url))
        raise AssertionError("no request may leave the server")

    monkeypatch.setattr(httpx.AsyncClient, "send", spy)
    r = client.get("/api/fetch-sheet", params={"url": url}, headers={"Fly-Client-IP": "ssrf-test"})
    assert r.status_code == 400
    assert fetched == []


@pytest.mark.parametrize("target", [
    "http://169.254.169.254/latest/meta-data/",
    "http://127.0.0.1:8080/",
    "https://evil.example/",
])
def test_a_redirect_off_the_chord_sites_is_not_followed(target):
    from caspian.sources.tab4u import Tab4uSource
    from caspian.sources.ultimate_guitar import UltimateGuitarSource

    sent = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(str(request.url))
        if safe_url.site_of(str(request.url)):
            return httpx.Response(302, headers={"location": target})
        return httpx.Response(200, text="internal data")

    for source in (Tab4uSource(), UltimateGuitarSource()):
        source.client._transport = httpx.MockTransport(handler)
        source.client._mounts = {}  # no proxy: every request goes to the mock
        source.rate_limit_delay = 0
        url = "https://www.tab4u.com/x.html" if isinstance(source, Tab4uSource) else "https://tabs.ultimate-guitar.com/tab/x"
        with pytest.raises(safe_url.UnsafeUrlError):
            asyncio.run(source.fetch(url))
    assert all(safe_url.site_of(u) for u in sent), sent


# --- Ids that become file names ---

@pytest.mark.parametrize("bad", ["..", "../users/x", "a/b", "a\\b", "", "x" * 65, ".", "a.json", "\x00"])
def test_ids_cannot_name_other_files(bad):
    with pytest.raises(BadIdError):
        safe_id(bad)


def test_repositories_refuse_path_ids(tmp_path):
    songs = JsonFileSongRepository(base_dir=tmp_path / "songs")
    users = JsonFileUserRepository(base_dir=tmp_path / "users")
    with pytest.raises(BadIdError):
        asyncio.run(songs.get("x", user_id="../users"))
    with pytest.raises(BadIdError):
        asyncio.run(songs.delete("../../users/abc", user_id="u1"))
    with pytest.raises(BadIdError):
        asyncio.run(users.get("../songs/u1/abc"))
    assert safe_id("3f9a0c12bd4e") == "3f9a0c12bd4e" and safe_id("local") == "local"


def test_song_urls_with_odd_ids_are_not_found(client):
    from caspian.auth.middleware import get_current_user

    api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "..", "email": "x", "tier": "free"}
    try:
        assert client.get("/api/songs/abc").status_code == 404
        assert client.delete("/api/songs/abc").status_code == 404
    finally:
        api.app.dependency_overrides.clear()


# --- Auth ---

def test_token_tier_claim_does_not_make_pro(client, monkeypatch, tmp_path):
    """A token saying tier=pro (forged with a leaked secret) can't spend the server's AI keys."""
    from caspian.auth.service import create_token

    repo = JsonFileUserRepository(base_dir=tmp_path / "users")
    asyncio.run(repo.save(UserDocument(id="u1", email="a@b.c", password_hash="x", tier="free")))
    monkeypatch.setattr(api, "user_repo", repo)
    monkeypatch.setattr(api, "scan_sheet_image", AsyncMock(return_value={"sections": []}))
    token = create_token("u1", "a@b.c", "pro")
    r = client.post("/api/scan-sheet", files={"file": ("s.png", b"\x89PNG", "image/png")},
                    headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 403
    api.scan_sheet_image.assert_not_called()


@pytest.mark.parametrize("make", [
    lambda: jwt.encode({"sub": "u1", "email": "x", "tier": "pro"}, "wrong-secret", algorithm="HS256"),
    lambda: jwt.encode({"sub": "u1", "email": "x", "tier": "pro"}, None, algorithm="none"),
    lambda: "not.a.token",
])
def test_bad_tokens_are_refused(client, make):
    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {make()}"})
    assert r.status_code == 401


def test_signing_key_on_fly_needs_the_volume_key(monkeypatch, tmp_path):
    """On Fly the env secret alone (readable through the old hole) can't sign tokens."""
    import importlib

    import caspian.auth.service as service

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CASPIAN_JWT_SECRET", "env-secret")
    monkeypatch.setenv("FLY_APP_NAME", "caspian")
    try:
        importlib.reload(service)
        key_file = tmp_path / ".data" / "auth" / "jwt-key-2026-12-14"
        assert key_file.exists() and (key_file.stat().st_mode & 0o077) == 0
        token = service.create_token("u1", "a@b.c", "free")
        assert service.decode_token(token)["sub"] == "u1"
        forged = jwt.encode({"sub": "u1", "email": "a", "tier": "pro", "exp": 9999999999}, "env-secret", algorithm="HS256")
        with pytest.raises(jwt.InvalidTokenError):
            service.decode_token(forged)
        first = service.JWT_SECRET
        importlib.reload(service)
        assert service.JWT_SECRET == first  # the same key after a restart
    finally:
        monkeypatch.delenv("FLY_APP_NAME")
        monkeypatch.delenv("CASPIAN_JWT_SECRET")
        importlib.reload(service)


def test_long_password_is_a_clear_error_not_a_crash(client, monkeypatch, tmp_path):
    monkeypatch.setattr(api, "user_repo", JsonFileUserRepository(base_dir=tmp_path / "users"))
    r = client.post("/api/auth/register", json={"email": "a@b.c", "password": "x" * 100},
                    headers={"Fly-Client-IP": "pw-test"})
    assert r.status_code == 400
    r = client.post("/api/auth/login", json={"email": "a@b.c", "password": "x" * 100},
                    headers={"Fly-Client-IP": "pw-test"})
    assert r.status_code == 401


def test_password_guessing_is_rate_limited(client, monkeypatch, tmp_path):
    monkeypatch.setattr(api, "user_repo", JsonFileUserRepository(base_dir=tmp_path / "users"))
    codes = [client.post("/api/auth/login", json={"email": "a@b.c", "password": "guess"},
                         headers={"Fly-Client-IP": "guesser"}).status_code for _ in range(12)]
    assert codes[:10] == [401] * 10 and codes[-1] == 429


# --- Request limits and headers ---

def test_oversized_body_is_refused_before_reading(client):
    r = client.post("/api/analyze", content=b"x" * (3 * 1024 * 1024),
                    headers={"content-type": "application/json"})
    assert r.status_code == 413


def test_security_headers_on_pages_and_api(client):
    for path in ("/api/llm-status", "/"):
        h = client.get(path).headers
        assert h["x-content-type-options"] == "nosniff"
        assert h["x-frame-options"] == "DENY"
        assert "frame-ancestors 'none'" in h["content-security-policy"]
        assert "script-src 'self'" in h["content-security-policy"]


def test_cors_does_not_allow_other_sites(client):
    r = client.get("/api/llm-status", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in r.headers


def test_uberchord_names_are_bounded(client):
    assert client.get("/api/uberchord/" + "A" * 100).status_code == 400


# --- Secrets never in the repository ---

def test_no_env_files_are_tracked():
    import subprocess

    root = Path(__file__).resolve().parents[1]
    tracked = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True).stdout.split()
    assert not [f for f in tracked if Path(f).name in (".env", ".env.local", ".env.production")]


# --- Second audit, 15 Dec 2026 ---

def _register(client, email, password, ip="signup-test"):
    return client.post("/api/auth/register", json={"email": email, "password": password},
                       headers={"Fly-Client-IP": ip})


def _login(client, email, password, ip="signup-test"):
    return client.post("/api/auth/login", json={"email": email, "password": password},
                       headers={"Fly-Client-IP": ip})


@pytest.mark.parametrize("twin", [" alice@x.com", "ALICE@x.com", " Alice@X.com ", "alice@x.com\t", "ａlice@x.com"])
def test_an_email_cannot_get_a_second_account(client, monkeypatch, tmp_path, twin):
    """Sign-up stored " ALICE@x.com" as "alice@x.com" but checked for " alice@x.com":
    a second account with the same email locked the first one out."""
    monkeypatch.setattr(api, "user_repo", JsonFileUserRepository(base_dir=tmp_path / "users"))
    assert _register(client, "alice@x.com", "secret123").status_code == 201
    assert _register(client, twin, "hacker999").status_code == 409
    assert _login(client, "alice@x.com", "secret123").status_code == 200
    assert _login(client, "alice@x.com", "hacker999").status_code == 401


def test_an_email_with_two_accounts_signs_in_to_the_first(monkeypatch, tmp_path):
    """Twins made before the fix: the account made first is the email's owner."""
    repo = JsonFileUserRepository(base_dir=tmp_path / "users")
    from caspian.auth.service import hash_password, login
    asyncio.run(repo.save(UserDocument(id="b" * 12, email="alice@x.com", password_hash=hash_password("hacker999"),
                                       created_at="2026-12-15T00:00:00+00:00")))
    asyncio.run(repo.save(UserDocument(id="a" * 12, email="alice@x.com", password_hash=hash_password("secret123"),
                                       created_at="2026-03-01T00:00:00+00:00")))
    user, _ = asyncio.run(login("alice@x.com", "secret123", repo))
    assert user.id == "a" * 12
    with pytest.raises(ValueError):
        asyncio.run(login("alice@x.com", "hacker999", repo))


def test_one_user_cannot_read_change_or_delete_anothers_songs(client, monkeypatch, tmp_path):
    monkeypatch.setattr(api, "user_repo", JsonFileUserRepository(base_dir=tmp_path / "users"))
    monkeypatch.setattr(api, "song_repo", JsonFileSongRepository(base_dir=tmp_path / "songs"))
    alice = {"Authorization": "Bearer " + _register(client, "alice@x.com", "secret123").json()["token"]}
    bob = {"Authorization": "Bearer " + _register(client, "bob@x.com", "secret456").json()["token"]}
    song = client.post("/api/songs", json={"title": "Alice's", "input_text": "C G Am F"}, headers=alice).json()
    sid = song["id"]
    assert client.get(f"/api/songs/{sid}", headers=bob).status_code == 404
    assert client.put(f"/api/songs/{sid}", json={"title": "mine"}, headers=bob).status_code == 404
    assert client.post(f"/api/songs/{sid}/touch", headers=bob).status_code == 404
    assert client.delete(f"/api/songs/{sid}", headers=bob).status_code == 404
    assert client.get("/api/songs", headers=bob).json() == []
    assert client.get("/api/songs").status_code == 401
    kept = client.get(f"/api/songs/{sid}", headers=alice).json()
    assert kept["title"] == "Alice's" and kept["user_id"] == song["user_id"]


def _seconds(fn, *args):
    import time
    t = time.perf_counter()
    fn(*args)
    return time.perf_counter() - t


def test_unclosed_ug_chord_tags_take_no_time():
    """70,000 "[ch]" with no "[/ch]" (what anyone can POST to /api/send) took 77 s."""
    from caspian.sources.ultimate_guitar import read_ug_content
    assert _seconds(read_ug_content, "[ch]" * 70_000) < 2


def test_a_sent_page_of_unclosed_tags_answers_quickly(client):
    import json
    payload = {"site": "ug", "url": "https://tabs.ultimate-guitar.com/tab/x",
               "data": {"tab": {"song_name": "x", "artist_name": "y"},
                        "tab_view": {"wiki_tab": {"content": "[ch]" * 70_000}}}}
    # Unencoded brackets: parse_qs reads them, so 70,000 tags fit the 300 KB limit.
    r = client.post("/api/send", content="payload=" + json.dumps(payload).replace(" ", ""),
                    headers={"content-type": "application/x-www-form-urlencoded"}, follow_redirects=False)
    key = r.headers["location"].split("#send=")[1]
    import time
    t = time.perf_counter()
    client.get(f"/api/send/{key}")
    assert time.perf_counter() - t < 5


def test_a_long_blank_line_takes_no_time():
    from caspian.parsing.paste_cleanup import clean_paste
    assert _seconds(clean_paste, " " * 100_000) < 1


def test_repeated_progressions_are_found_fast():
    """The old pairwise search took minutes on one 2,000-chord section."""
    import random
    from caspian.analysis.patterns import detect_repeated_progressions
    from caspian.parsing.chord_parser import parse_chord
    pool = [parse_chord(s) for s in ("C", "G", "Am", "F", "Dm7", "E7")]
    chords = [random.choice(pool) for _ in range(2000)]
    assert _seconds(detect_repeated_progressions, chords) < 3


def test_repeated_progressions_report_as_before():
    from caspian.analysis.patterns import detect_repeated_progressions
    from caspian.parsing.chord_parser import parse_chord
    chords = [parse_chord(s) for s in "C G Am F C G Am F Dm G C".split()]
    found = [(p.detail, p.positions) for p in detect_repeated_progressions(chords)]
    assert found[0] == ("Repeated: C → G", [0, 4])
    assert ("Repeated: C → G → Am → F", [0, 4]) in found
    assert len({d for d, _ in found}) == len(found)


def test_a_huge_paste_is_refused_not_analyzed(client):
    line = "C G Am F Dm7 E7 Bb Gsus4\nla la la\n"
    r = client.post("/api/analyze", json={"text": line * 250})  # 2,000 chords
    assert r.status_code == 413
    assert client.post("/api/analyze", json={"text": "C " * 150_000}).status_code == 422
    assert client.post("/api/detect-format", json={"text": "C " * 150_000}).status_code == 422
    assert client.post("/api/analyze", json={"text": line * 20}).status_code == 200


def test_analysis_routes_are_rate_limited(client):
    codes = [client.post("/api/detect-format", json={"text": "C G"}, headers={"Fly-Client-IP": "busy"}).status_code
             for _ in range(95)]
    assert codes[0] == 200 and codes[-1] == 429


def test_sheet_scans_are_rate_limited(client):
    codes = [client.post("/api/scan-sheet", headers={"Fly-Client-IP": "scanner"}).status_code for _ in range(8)]
    assert codes[-1] == 429


def test_one_account_cannot_fill_the_volume(client, monkeypatch, tmp_path):
    monkeypatch.setattr(api, "user_repo", JsonFileUserRepository(base_dir=tmp_path / "users"))
    monkeypatch.setattr(api, "song_repo", JsonFileSongRepository(base_dir=tmp_path / "songs"))
    monkeypatch.setattr(api, "MAX_SONGS_PER_USER", 3)
    me = {"Authorization": "Bearer " + _register(client, "fill@x.com", "secret123").json()["token"]}
    codes = [client.post("/api/songs", json={"title": str(i)}, headers=me).status_code for i in range(4)]
    assert codes == [201, 201, 201, 409]
    assert client.post("/api/songs", json={"input_text": "x" * 300_000}, headers=me).status_code == 422


def test_writes_stop_when_the_volume_is_almost_full(client, monkeypatch, tmp_path):
    import shutil
    monkeypatch.setattr(api, "user_repo", JsonFileUserRepository(base_dir=tmp_path / "users"))
    monkeypatch.setattr(shutil, "disk_usage", lambda p: shutil._ntuple_diskusage(10**10, 10**10 - 10, 10))
    assert _register(client, "late@x.com", "secret123").status_code == 507


def test_sheet_cache_keeps_a_bounded_number_of_pages(tmp_path):
    from caspian.sources.base import RawChordSheet
    from caspian.sources.cache import DiskCache
    cache = DiskCache(tmp_path, max_entries=20)
    sheet = RawChordSheet(title="t", artist="a", sections=[], source_url="https://www.tab4u.com/x")
    for i in range(60):
        cache.set(f"https://www.tab4u.com/x?{i}", "tab4u", sheet)
    assert len(list((tmp_path / "tab4u").glob("*.json"))) <= 20
