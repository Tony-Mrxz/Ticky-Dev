"""
Free live-synced lyrics fetcher and LRC parser for Ticky's Notch Media Player.

Providers (no API keys required):
1. LRCLIB (https://lrclib.net/api/get & /api/search) — timestamped LRC synced lyrics
2. Lyrics.ovh (https://api.lyrics.ovh/v1/...) — unsynced plain lyrics fallback

All network I/O runs asynchronously in a QThread worker and results are cached in memory.
"""

from __future__ import annotations

import bisect
import re
import urllib.parse
from typing import Dict, List, Optional, Tuple

import requests
from PySide6.QtCore import QObject, QThread, Signal


LRC_TAG_RE = re.compile(r"\[(\d{1,3}):(\d{2})(?:[.:](\d{1,3}))?\]")
OFFSET_TAG_RE = re.compile(r"\[offset:\s*([+-]?\d+)\s*\]", re.IGNORECASE)
TITLE_NOISE_RE = re.compile(
    r"\s*(?:\([^)]*(?:official|video|audio|lyric|lyrical|lyrics|visualizer|remaster|remastered|live|hd|4k|8d|reverb|slowed|explicit|feat\.?|ft\.?|from\b)[^)]*\)|"
    r"\[[^\]]*(?:official|video|audio|lyric|lyrical|lyrics|visualizer|remaster|remastered|live|hd|4k|from\b)[^\]]*\])\s*",
    re.IGNORECASE,
)


def split_artists(artist: str) -> List[str]:
    """Extract individual artist names cleanly from multi-artist strings."""
    a = re.sub(r"\s*-\s*Topic$", "", (artist or "").strip(), flags=re.IGNORECASE).strip()
    if not a or a.lower() in ("unknown", "unknown artist", "windows media", "youtube", "spotify"):
        return []
    parts = [p.strip() for p in re.split(r"\s*[,&/•]\s*|\s+(?:feat\.?|ft\.?|featuring|with|and|x)\s+", a, flags=re.IGNORECASE) if p.strip()]
    return parts


def clean_track_metadata(title: str, artist: str) -> Tuple[str, str]:
    """Strip common video/streaming/YouTube noise tags to improve lyrics matching accuracy."""
    t = (title or "").strip()
    a = (artist or "").strip()

    # Pipe-separated YouTube titles: "Arere Yekkada | Nenu Local | Nani" -> "Arere Yekkada"
    if "|" in t:
        t = t.split("|", 1)[0].strip()

    t = TITLE_NOISE_RE.sub(" ", t).strip()
    t = re.sub(
        r"\s*(?:-|–|—)?\s*(?:full\s+)?(?:video|audio|lyrical)\s*(?:song|video)?\b.*$",
        "",
        t,
        flags=re.IGNORECASE,
    ).strip()

    # Strip trailing "- Topic" on YouTube Music auto-generated artist channels
    a = re.sub(r"\s*-\s*Topic$", "", a, flags=re.IGNORECASE).strip()
    # Strip "feat. ..." / "ft. ..." from title
    t = re.sub(r"\s+(?:feat\.?|ft\.?|from)\s+.*$", "", t, flags=re.IGNORECASE).strip()

    artists = split_artists(a)
    first_artist = artists[0] if artists else ""

    # If title contains "Artist - Song", extract song name when artist matches or looks like YouTube title
    if " - " in t:
        left, right = t.split(" - ", 1)
        if first_artist and first_artist.lower() in left.lower():
            t = right.strip()
        elif left.strip() and right.strip() and any(k in left.lower() for k in ("t-series", "aditya", "sony", "zee", "lahari", "saregama")):
            t = right.strip()

    return re.sub(r"\s+", " ", t), re.sub(r"\s+", " ", first_artist)


def parse_lrc(lrc_text: str) -> List[Tuple[int, str]]:
    """
    Parse LRC formatted text into a sorted list of (time_ms, text) entries.
    Handles multi-timestamp lines (e.g. [00:15.20][01:22.40]Chorus) and [offset:...].
    """
    if not lrc_text:
        return []

    offset_ms = 0
    m_off = OFFSET_TAG_RE.search(lrc_text)
    if m_off:
        try:
            offset_ms = int(m_off.group(1))
        except ValueError:
            offset_ms = 0

    entries: List[Tuple[int, str]] = []
    for raw_line in lrc_text.splitlines():
        tags = list(LRC_TAG_RE.finditer(raw_line))
        if not tags:
            continue
        lyric_body = LRC_TAG_RE.sub("", raw_line).strip()
        if not lyric_body:
            continue

        for m in tags:
            mins = int(m.group(1))
            secs = int(m.group(2))
            frac = m.group(3) or "0"
            if len(frac) == 1:
                ms_part = int(frac) * 100
            elif len(frac) == 2:
                ms_part = int(frac) * 10
            else:
                ms_part = int(frac[:3])
            ts_ms = max(0, (mins * 60 + secs) * 1000 + ms_part - offset_ms)
            entries.append((ts_ms, lyric_body))

    entries.sort(key=lambda item: item[0])
    return entries


# ---------------------------------------------------------------------------
# Natural Phonetic Transliteration (Tenglish / Hinglish / Tanglish / etc.)
# ---------------------------------------------------------------------------
_INDIC_BLOCKS = (
    0x0900,  # Devanagari (Hindi / Marathi / Sanskrit)
    0x0980,  # Bengali
    0x0A00,  # Gurmukhi (Punjabi)
    0x0A80,  # Gujarati
    0x0B00,  # Oriya
    0x0B80,  # Tamil
    0x0C00,  # Telugu
    0x0C80,  # Kannada
    0x0D00,  # Malayalam
)

_INDIC_INDEP_VOWELS = {
    0x04: "a", 0x05: "a", 0x06: "aa", 0x07: "i", 0x08: "ee",
    0x09: "u", 0x0A: "oo", 0x0B: "ru", 0x0C: "lu",
    0x0D: "e", 0x0E: "e", 0x0F: "e", 0x10: "ai",
    0x11: "o", 0x12: "o", 0x13: "o", 0x14: "au",
}

_INDIC_MATRAS = {
    0x3E: "aa", 0x3F: "i", 0x40: "ee", 0x41: "u", 0x42: "oo",
    0x43: "ru", 0x44: "roo", 0x45: "ae", 0x46: "e", 0x47: "e",
    0x48: "ai", 0x49: "o", 0x4A: "o", 0x4B: "o", 0x4C: "au",
    0x55: "ai", 0x56: "au",
}

_INDIC_CONSONANTS = {
    0x15: "k",  0x16: "kh", 0x17: "g",  0x18: "gh", 0x19: "ng",
    0x1A: "ch", 0x1B: "chh",0x1C: "j",  0x1D: "jh", 0x1E: "ny",
    0x1F: "t",  0x20: "th", 0x21: "d",  0x22: "dh", 0x23: "n",
    0x24: "t",  0x25: "th", 0x26: "d",  0x27: "dh", 0x28: "n",
    0x29: "n",
    0x2A: "p",  0x2B: "ph", 0x2C: "b",  0x2D: "bh", 0x2E: "m",
    0x2F: "y",  0x30: "r",  0x31: "r",  0x32: "l",  0x33: "l",
    0x34: "zh", 0x35: "v",  0x36: "sh", 0x37: "sh", 0x38: "s",
    0x39: "h",
}

# Nukta-modified / Tamil extra consonants
_INDIC_EXTRA_CHARS = {
    0x0958: "q", 0x0959: "kh", 0x095A: "gh", 0x095B: "z",
    0x095C: "d", 0x095D: "dh", 0x095E: "f",  0x095F: "y",
    0x0C58: "ts", 0x0C59: "dz",
}


def has_non_latin_script(text: str) -> bool:
    """True when text contains Indic/CJK/Cyrillic/Arabic script needing transliteration or fallback font."""
    for ch in text or "":
        if ord(ch) > 0x024F:
            # Exclude punctuation / musical notes / emojis
            if 0x0370 <= ord(ch) <= 0x1FFF or 0x3040 <= ord(ch) <= 0xD7AF:
                return True
    return False


def has_indic_script(text: str) -> bool:
    for ch in text or "":
        code = ord(ch)
        if 0x0900 <= code <= 0x0D7F:
            return True
    return False


def _indic_block_base(code: int) -> Optional[int]:
    for base in _INDIC_BLOCKS:
        if base <= code <= base + 0x7F:
            return base
    return None


def _anusvara_sound(next_ch: Optional[str]) -> str:
    """Assimilate anusvara (ం / ं) naturally: 'm' before labials/end, 'n' before dentals/velars."""
    if not next_ch:
        return "m"
    code = ord(next_ch)
    base = _indic_block_base(code)
    if base is None:
        return "m"
    off = code - base
    if off in (0x2A, 0x2B, 0x2C, 0x2D, 0x2E, 0x35):  # p, ph, b, bh, m, v
        return "m"
    return "n"


def transliterate_to_roman(text: str) -> str:
    """
    Convert Indic scripts (Telugu, Hindi/Devanagari, Tamil, Kannada, Malayalam, etc.)
    into clean, readable natural Tenglish / Hinglish / Romanized lyrics (zero diacritics),
    matching the style shown on Spotify. Leaves Latin text and punctuation intact.
    """
    if not text or not has_indic_script(text):
        return text or ""

    out: List[str] = []
    n = len(text)
    i = 0

    while i < n:
        ch = text[i]
        code = ord(ch)
        if code in _INDIC_EXTRA_CHARS:
            stem = _INDIC_EXTRA_CHARS[code]
            nxt = text[i + 1] if i + 1 < n else None
            nxt_base = _indic_block_base(ord(nxt)) if nxt else None
            nxt_off = (ord(nxt) - nxt_base) if nxt_base is not None else -1
            if nxt_off == 0x4D:
                out.append(stem)
                i += 2
            elif nxt_off in _INDIC_MATRAS:
                out.append(stem + _INDIC_MATRAS[nxt_off])
                i += 2
            else:
                out.append(stem + "a")
                i += 1
            continue

        base = _indic_block_base(code)
        if base is None:
            out.append(ch)
            i += 1
            continue

        off = code - base

        # Chandrabindu / Anusvara
        if off in (0x01, 0x02):
            nxt = text[i + 1] if i + 1 < n else None
            out.append(_anusvara_sound(nxt))
            i += 1
            continue

        # Visarga
        if off == 0x03:
            out.append("ha")
            i += 1
            continue

        # Independent vowels
        if off in _INDIC_INDEP_VOWELS:
            out.append(_INDIC_INDEP_VOWELS[off])
            i += 1
            continue

        # Digits 0..9 in Indic blocks (+0x66..+0x6F)
        if 0x66 <= off <= 0x6F:
            out.append(str(off - 0x66))
            i += 1
            continue

        # Consonant + optional Nukta (+0x3C) + optional Virama (+0x4D) or Matra
        if off in _INDIC_CONSONANTS:
            stem = _INDIC_CONSONANTS[off]
            j = i + 1
            # Handle optional nukta
            if j < n and (ord(text[j]) - base) == 0x3C:
                nukta_map = {"k": "q", "kh": "kh", "g": "gh", "j": "z", "ph": "f", "d": "r", "dh": "rh"}
                stem = nukta_map.get(stem, stem)
                j += 1

            # Handle Devanagari "ksha" (క+్+ష / क+्+ष -> ksh) and Telugu జ్ఞ (gny) smoothly
            nxt_off = -1
            if j < n:
                nxt_base = _indic_block_base(ord(text[j]))
                if nxt_base == base:
                    nxt_off = ord(text[j]) - base

            if nxt_off == 0x4D:  # Virama / Halant -> suppresses inherent 'a'
                out.append(stem)
                i = j + 1
            elif nxt_off in _INDIC_MATRAS:
                out.append(stem + _INDIC_MATRAS[nxt_off])
                i = j + 1
            elif base == 0x0900 and (j >= n or _indic_block_base(ord(text[j])) is None):
                # Modern Hindi / Marathi drops trailing inherent schwa at word end
                out.append(stem)
                i = j
            else:
                out.append(stem + "a")
                i = j
            continue

        # Standalone vowel length marks / misc signs
        if off in _INDIC_MATRAS:
            out.append(_INDIC_MATRAS[off])
        elif off in (0x64, 0x65):  # Danda / double danda
            out.append(".")
        i += 1

    res = "".join(out)
    # Clean overly long trailing double-a at word end (e.g. "vaanaa" -> "vaana") unless single short word
    res = re.sub(r"([bcdfghjklmnpqrstvwxyz])aa\b", r"\1a", res, flags=re.IGNORECASE)
    return res


def find_lyric_window(lines: List[Tuple[int, str]], progress_ms: int, romanize: bool = True) -> Tuple[int, str, str, str]:
    """
    Find the active 3-line lyrics window (prev_line, current_line, next_line)
    for the given playback position in milliseconds.
    Returns (active_index, prev_line, current_line, next_line).
    """
    if not lines:
        return -1, "", "", ""

    timestamps = [item[0] for item in lines]
    # Small +180ms look-ahead makes visual transitions feel right on the beat
    idx = bisect.bisect_right(timestamps, max(0, int(progress_ms) + 180)) - 1

    if idx < 0:
        nxt = lines[0][1]
        if romanize:
            nxt = transliterate_to_roman(nxt)
        return -1, "", "♪  ♪  ♪", nxt

    prev_line = lines[idx - 1][1] if idx - 1 >= 0 else ""
    curr_line = lines[idx][1]
    next_line = lines[idx + 1][1] if idx + 1 < len(lines) else ""
    if romanize:
        prev_line = transliterate_to_roman(prev_line)
        curr_line = transliterate_to_roman(curr_line)
        next_line = transliterate_to_roman(next_line)
    return idx, prev_line, curr_line, next_line


def fetch_lyrics_sync(
    title: str,
    artist: str,
    album: str = "",
    duration_ms: int = 0,
) -> Dict[str, object]:
    """
    Blocking HTTP lookup against free lyrics APIs.
    Returns:
      {
        "found": bool,
        "synced": bool,
        "lines": list[(time_ms, text)],
        "plain_lines": list[str],
        "source": str,
        "instrumental": bool,
      }
    """
    empty_res = {
        "found": False,
        "synced": False,
        "lines": [],
        "plain_lines": [],
        "source": "",
        "instrumental": False,
    }

    raw_title = (title or "").strip()
    raw_artist = (artist or "").strip()
    if not raw_title or raw_title.lower() in ("no active playback", "unknown track", "not playing"):
        return empty_res

    clean_title, clean_artist = clean_track_metadata(raw_title, raw_artist)
    all_artists = split_artists(raw_artist)
    dur_sec = max(0, int(round(duration_ms / 1000.0))) if duration_ms and duration_ms > 0 else 0
    clean_album = "" if (album or "").strip().lower() in ("youtube", "youtube music", "chrome", "edge", "browser") else (album or "").strip()

    headers = {"User-Agent": "TickyDesktopCompanion/1.3.6 (https://github.com/Tony-Mrxz/Ticky-Dev)"}

    # 1. LRCLIB exact match (/api/get)
    get_candidates = [
        (raw_title, raw_artist, clean_album),
        (clean_title, clean_artist, ""),
    ]
    for q_title, q_artist, q_album in get_candidates:
        if not q_title:
            continue
        params = {"track_name": q_title}
        if q_artist and q_artist.lower() not in ("unknown", "unknown artist", "windows media"):
            params["artist_name"] = q_artist
        if q_album:
            params["album_name"] = q_album
        if dur_sec > 0:
            params["duration"] = str(dur_sec)
        try:
            r = requests.get("https://lrclib.net/api/get", params=params, headers=headers, timeout=4.5)
            if r.status_code == 200:
                payload = r.json() or {}
                res = _parse_lrclib_record(payload)
                if res["found"]:
                    return res
        except Exception:
            pass

    # 2. LRCLIB search fallback (/api/search) — try artists first, then title-only!
    search_queries = []
    for art in all_artists[:3]:
        if clean_title:
            search_queries.append({"track_name": clean_title, "artist_name": art})
    if clean_title and clean_artist:
        search_queries.append({"q": f"{clean_title} {clean_artist}"})
    if clean_title:
        search_queries.append({"track_name": clean_title})
        search_queries.append({"q": clean_title})

    for sparams in search_queries:
        try:
            r = requests.get("https://lrclib.net/api/search", params=sparams, headers=headers, timeout=4.5)
            if r.status_code == 200:
                results = r.json() or []
                if isinstance(results, list) and results:
                    best = _pick_best_lrclib_match(results, dur_sec, clean_title, all_artists)
                    if best:
                        res = _parse_lrclib_record(best)
                        if res["found"]:
                            return res
        except Exception:
            pass

    # 3. NetEase Cloud Music synced lyrics fallback (free public API)
    if clean_title:
        netease_res = _fetch_netease_lyrics(clean_title, clean_artist, headers)
        if netease_res and netease_res.get("found"):
            return netease_res

    # 4. Lyrics.ovh unsynced fallback
    for art in (all_artists[:2] or ([clean_artist] if clean_artist else [])):
        if not clean_title or not art:
            continue
        try:
            url = (
                f"https://api.lyrics.ovh/v1/"
                f"{urllib.parse.quote(art)}/{urllib.parse.quote(clean_title)}"
            )
            r = requests.get(url, headers=headers, timeout=4.0)
            if r.status_code == 200:
                lyrics_txt = (r.json() or {}).get("lyrics", "").strip()
                if lyrics_txt:
                    plain = [ln.strip() for ln in lyrics_txt.splitlines() if ln.strip()]
                    return {
                        "found": True,
                        "synced": False,
                        "lines": [],
                        "plain_lines": plain,
                        "source": "lyrics.ovh",
                        "instrumental": False,
                    }
        except Exception:
            pass

    return empty_res


def _fetch_netease_lyrics(title: str, artist: str, headers: dict) -> Optional[Dict[str, object]]:
    """Query NetEase Cloud Music public search + lyric endpoint as a synced LRC backup."""
    try:
        q = f"{title} {artist}".strip() if artist else title
        sr = requests.get(
            "https://music.163.com/api/search/get",
            params={"s": q, "type": 1, "limit": 5},
            headers={**headers, "Referer": "https://music.163.com/"},
            timeout=4.0,
        )
        if sr.status_code != 200:
            return None
        songs = ((sr.json() or {}).get("result") or {}).get("songs") or []
        if not songs:
            return None
        title_l = title.lower()
        # Pick best matching song id
        best_id = None
        for s in songs:
            s_name = (s.get("name") or "").lower()
            if title_l in s_name or s_name in title_l:
                best_id = s.get("id")
                break
        if best_id is None:
            best_id = songs[0].get("id")
        if not best_id:
            return None

        lr = requests.get(
            "https://music.163.com/api/song/lyric",
            params={"id": best_id, "lv": 1, "kv": 1, "tv": -1},
            headers={**headers, "Referer": "https://music.163.com/"},
            timeout=4.0,
        )
        if lr.status_code != 200:
            return None
        lrc_raw = (((lr.json() or {}).get("lrc") or {}).get("lyric") or "").strip()
        if not lrc_raw:
            return None
        parsed = parse_lrc(lrc_raw)
        if parsed:
            return {
                "found": True,
                "synced": True,
                "lines": parsed,
                "plain_lines": [ln for _, ln in parsed],
                "source": "netease",
                "instrumental": False,
            }
    except Exception:
        pass
    return None


def _parse_lrclib_record(payload: dict) -> Dict[str, object]:
    if not isinstance(payload, dict):
        return {"found": False, "synced": False, "lines": [], "plain_lines": [], "source": "", "instrumental": False}

    if payload.get("instrumental"):
        return {
            "found": True,
            "synced": True,
            "lines": [(0, "♪ Instrumental ♪")],
            "plain_lines": ["Instrumental"],
            "source": "lrclib",
            "instrumental": True,
        }

    synced_raw = (payload.get("syncedLyrics") or "").strip()
    plain_raw = (payload.get("plainLyrics") or "").strip()

    synced_lines = parse_lrc(synced_raw) if synced_raw else []
    plain_lines = [ln.strip() for ln in plain_raw.splitlines() if ln.strip()] if plain_raw else []

    if synced_lines:
        return {
            "found": True,
            "synced": True,
            "lines": synced_lines,
            "plain_lines": plain_lines,
            "source": "lrclib",
            "instrumental": False,
        }
    if plain_lines:
        return {
            "found": True,
            "synced": False,
            "lines": [],
            "plain_lines": plain_lines,
            "source": "lrclib",
            "instrumental": False,
        }
    return {"found": False, "synced": False, "lines": [], "plain_lines": [], "source": "", "instrumental": False}


def _pick_best_lrclib_match(
    results: list,
    target_dur_sec: int,
    clean_title: str = "",
    artists: Optional[List[str]] = None,
) -> Optional[dict]:
    """Prefer synced lyrics matching title/artist closely and closest in duration."""
    title_l = (clean_title or "").lower()
    artist_lowers = [a.lower() for a in (artists or []) if a]

    def score(item: dict):
        has_synced = 1 if (item.get("syncedLyrics") or "").strip() else 0
        has_plain = 1 if (item.get("plainLyrics") or "").strip() else 0
        rec_title = (item.get("trackName") or item.get("name") or "").lower()
        rec_artist = (item.get("artistName") or "").lower()

        title_exact = 2 if (title_l and rec_title == title_l) else (1 if (title_l and title_l in rec_title) else 0)
        artist_hit = 1 if any(a in rec_artist for a in artist_lowers) else 0
        dur = item.get("duration") or 0
        dur_diff = abs(float(dur) - float(target_dur_sec)) if (target_dur_sec > 0 and dur) else 0.0
        return (has_synced, title_exact, artist_hit, has_plain, -dur_diff)

    ranked = sorted((r for r in results if isinstance(r, dict)), key=score, reverse=True)
    return ranked[0] if ranked else None


class LyricsFetchWorker(QThread):
    """Background worker fetching lyrics without blocking the notch animation loop."""
    lyrics_ready = Signal(str, object)  # (track_key, result_dict)

    def __init__(self, track_key: str, title: str, artist: str, album: str = "", duration_ms: int = 0, parent=None):
        super().__init__(parent)
        self.track_key = track_key
        self.title = title
        self.artist = artist
        self.album = album
        self.duration_ms = duration_ms
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        result = fetch_lyrics_sync(self.title, self.artist, self.album, self.duration_ms)
        if not self._cancelled:
            self.lyrics_ready.emit(self.track_key, result)


class LyricsService(QObject):
    """Coordinates cached async lyrics lookups for NotchWidget."""
    lyrics_loaded = Signal(str, object)  # (track_key, result_dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cache: Dict[str, Dict[str, object]] = {}
        self._inflight = set()
        self._workers: List[LyricsFetchWorker] = []

    @staticmethod
    def make_track_key(title: str, artist: str, album: str = "") -> str:
        return f"{(title or '').strip().lower()}|{(artist or '').strip().lower()}|{(album or '').strip().lower()}"

    def get_cached(self, track_key: str) -> Optional[Dict[str, object]]:
        return self._cache.get(track_key)

    def request_lyrics(self, title: str, artist: str, album: str = "", duration_ms: int = 0) -> Optional[Dict[str, object]]:
        """
        Return cached lyrics dict immediately if available; otherwise kick off an
        async background fetch and emit lyrics_loaded(track_key, result) when ready.
        """
        key = self.make_track_key(title, artist, album)
        if key in self._cache:
            return self._cache[key]
        if key in self._inflight:
            return None

        self._inflight.add(key)
        worker = LyricsFetchWorker(key, title, artist, album, duration_ms, parent=self)
        self._workers.append(worker)
        worker.lyrics_ready.connect(self._on_worker_done)
        worker.finished.connect(lambda w=worker: self._cleanup_worker(w))
        worker.start()
        return None

    def _on_worker_done(self, track_key: str, result: object) -> None:
        self._inflight.discard(track_key)
        if isinstance(result, dict):
            # Only cache successful lookups; don't trap transient failures/misses forever
            if result.get("found"):
                self._cache[track_key] = result
                if len(self._cache) > 64:
                    oldest = next(iter(self._cache))
                    self._cache.pop(oldest, None)
            self.lyrics_loaded.emit(track_key, result)

    def _cleanup_worker(self, worker: LyricsFetchWorker) -> None:
        if worker in self._workers:
            self._workers.remove(worker)
        worker.deleteLater()

    def shutdown(self) -> None:
        """Stop waiting on in-flight workers safely when the notch closes."""
        for worker in list(self._workers):
            worker.cancel()
            worker.setParent(None)
            try:
                worker.wait(250)
            except Exception:
                pass
        self._workers.clear()
        self._inflight.clear()
