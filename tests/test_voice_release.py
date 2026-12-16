"""Release checks for the 1.8.1 voice/service-worker changes (stdlib/pytest only)."""

from pathlib import Path

import chesscoach

SW_PATH = Path(__file__).resolve().parent.parent / "chesscoach" / "static" / "sw.js"


def _sw_text():
    return SW_PATH.read_text(encoding="utf-8")


def test_version_bumped():
    assert chesscoach.__version__ == "1.8.1"


def test_sw_shell_precaches_tts_manifest():
    text = _sw_text()
    assert "VERSION = 'coach-1.8.1'" in text
    assert "./tts/manifest.json" in text


def test_sw_caches_tts_clips_under_tts_cache():
    text = _sw_text()
    assert "TTS_CACHE" in text
    assert "coach-tts-v1" in text
    assert "/tts/" in text
    tts_branch = text.split("url.pathname.includes('/tts/')", 1)
    assert len(tts_branch) == 2, "fetch handler must handle /tts/ paths"
    branch = tts_branch[1].split("return;", 1)[0]
    assert "TTS_CACHE" in branch
    assert "cache.match(request)" in branch
    assert "cache.put(request" in branch
    assert "fetch(request)" in branch


def test_sw_shell_is_network_first_with_cache_fallback():
    text = _sw_text()
    shell_branch = text.split("url.pathname.includes('/tts/')", 1)[1].split("return;", 1)[1]
    assert "fetch(request)" in shell_branch
    assert "caches.match(request)" in shell_branch
    # Network request must be initiated before the cache fallback (no stale shell on first reload).
    assert shell_branch.index("fetch(request)") < shell_branch.index("caches.match(request)")
    assert "cache.put(request, copy)" in shell_branch


def test_sw_never_intercepts_api():
    text = _sw_text()
    api_guard = "if (url.pathname.startsWith('/api/')) return;"
    assert api_guard in text
    # API guard must come before the TTS cache branch.
    assert text.index(api_guard) < text.index("url.pathname.includes('/tts/')")


def test_sw_activate_keeps_current_and_tts_caches():
    text = _sw_text()
    activate = text.split("self.addEventListener('activate'", 1)[1].split("self.addEventListener('fetch'", 1)[0]
    assert "key.startsWith('coach-')" in activate
    assert "key !== VERSION" in activate
    assert "key !== TTS_CACHE" in activate
