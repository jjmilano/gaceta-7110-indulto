#!/usr/bin/env python3
"""Automated verification suite for the Gaceta Oficial N. 7.110 static site."""

from __future__ import annotations

import functools
import http.server
import json
import re
import socketserver
import threading
import urllib.request
from collections import Counter
from pathlib import Path

from PIL import Image

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"

DISALLOWED_PARTISAN_PATTERNS = [
    r"\bmaldito\b",
    r"\bmaldita\b",
    r"\bdictador\s+asesino\b",
    r"\bregimen\s+criminal\b",
    r"\brégimen\s+criminal\b",
    r"\btirano\b",
]

UNSAFE_JS_PATTERNS = [
    r"\.innerHTML\b",
    r"\.outerHTML\b",
    r"\bdocument\.write\s*\(",
    r"\beval\s*\(",
    r"\bnew\s+Function\b",
    r"\binsertAdjacentHTML\b",
]

EXPECTED_CATEGORIES = {
    "politica": 24,
    "militar": 11,
    "sociedad": 9,
    "extranjeros": 24,
}


def verify_beneficiaries() -> dict[int, dict[str, object]]:
    path = DATA_DIR / "beneficiaries.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    entries = payload["entries"]

    assert len(entries) == 1007, f"Expected 1007 entries, got {len(entries)}"
    ids = [entry["n"] for entry in entries]
    assert ids == list(range(1, 1008)), "IDs are not strictly sequential 1..1007"

    counts = Counter()
    by_num: dict[int, dict[str, object]] = {}
    for entry in entries:
        assert entry["name"].strip(), f"Empty name at {entry}"
        assert entry["docId"].strip(), f"Empty docId at {entry}"
        assert "[0x" not in entry["name"], f"Undecoded char in name at {entry}"
        assert "[0x" not in entry["docId"], f"Undecoded char in docId at {entry}"
        assert 1 <= int(entry["page"]) <= 7, f"Unexpected page at {entry}"
        counts[entry["docType"]] += 1
        by_num[int(entry["n"])] = entry

    assert counts["V"] == 925, f"Expected V=925, got {counts['V']}"
    assert counts["PASAPORTE"] == 73, f"Expected PASAPORTE=73, got {counts['PASAPORTE']}"
    assert counts["CC"] == 6, f"Expected CC=6, got {counts['CC']}"
    assert counts["E"] == 3, f"Expected E=3, got {counts['E']}"

    print(f"[PASS] beneficiaries.json: 1007 entries, counts={dict(counts)}")
    return by_num


def verify_documented_cases(by_num: dict[int, dict[str, object]]) -> None:
    path = DATA_DIR / "documented_cases.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    cases = payload["cases"]
    expected_total = sum(EXPECTED_CATEGORIES.values())
    assert len(cases) == expected_total, f"Expected {expected_total} cases, got {len(cases)}"

    seen_nums = set()
    cat_counts = Counter()
    for case in cases:
        num = int(case["gazetteNumber"])
        assert num not in seen_nums, f"Duplicate dossier for #{num}"
        seen_nums.add(num)
        assert num in by_num, f"Dossier #{num} missing in beneficiaries.json"
        official = by_num[num]
        assert case["officialName"] == official["name"], (
            f"Name mismatch for #{num}: {case['officialName']!r} != {official['name']!r}"
        )
        assert case["docId"] == official["docId"], (
            f"docId mismatch for #{num}: {case['docId']!r} != {official['docId']!r}"
        )
        assert int(case["page"]) == int(official["page"]), (
            f"Page mismatch for #{num}: {case['page']} != {official['page']}"
        )
        assert case["category"] in EXPECTED_CATEGORIES, f"Unknown category {case['category']} for #{num}"
        assert case["officialCharges"], f"Empty officialCharges for #{num}"
        assert case["prosecutionSummary"].strip(), f"Empty prosecutionSummary for #{num}"
        assert case["defenseAndNgoContext"].strip(), f"Empty defenseAndNgoContext for #{num}"
        assert case["pardonEffect"].strip(), f"Empty pardonEffect for #{num}"
        assert case["sources"], f"Empty sources for #{num}"
        cat_counts[case["category"]] += 1

    for cat, expected in EXPECTED_CATEGORIES.items():
        assert cat_counts[cat] == expected, f"Category {cat}: expected {expected}, got {cat_counts[cat]}"

    by_case_num = {int(c["gazetteNumber"]): c for c in cases}
    for num in (58, 119):
        assert by_case_num[num].get("profileTag") == "Exfuncionario chavista / disidente", (
            f"Missing/unexpected profileTag on #{num}: {by_case_num[num].get('profileTag')!r}"
        )

    print(f"[PASS] documented_cases.json: {expected_total} dossiers verbatim-matched, categories={dict(cat_counts)}")


def verify_decree() -> None:
    path = DATA_DIR / "decree.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert len(payload["considerandos"]) == 7, (
        f"Expected 7 considerandos, got {len(payload['considerandos'])}"
    )
    assert len(payload["articles"]) == 5, (
        f"Expected 5 articles, got {len(payload['articles'])}"
    )
    assert payload["signature"]["name"].strip()
    print("[PASS] decree.json: 7 considerandos, 5 articles, signature present")


def verify_assets_and_quality() -> None:
    og_path = PROJECT_DIR / "og-card.png"
    assert og_path.exists(), "og-card.png missing"
    with Image.open(og_path) as img:
        assert img.size == (1200, 630), f"og-card.png size {img.size} != (1200, 630)"

    post_path = PROJECT_DIR / "social-post-1.png"
    assert post_path.exists(), "social-post-1.png missing"
    with Image.open(post_path) as img:
        assert img.size == (1200, 675), f"social-post-1.png size {img.size} != (1200, 675)"

    gif_path = PROJECT_DIR / "social-preview.gif"
    assert gif_path.exists(), "social-preview.gif missing"
    assert gif_path.stat().st_size < 2_000_000, f"social-preview.gif too large: {gif_path.stat().st_size}"
    with Image.open(gif_path) as img:
        assert img.size == (1200, 675), f"social-preview.gif size {img.size} != (1200, 675)"
        assert getattr(img, "n_frames", 1) >= 5, f"social-preview.gif frames={getattr(img, 'n_frames', 1)}"

    fav_path = PROJECT_DIR / "favicon.svg"
    assert fav_path.exists(), "favicon.svg missing"
    assert "<svg" in fav_path.read_text(encoding="utf-8"), "favicon.svg invalid"

    html = (PROJECT_DIR / "index.html").read_text(encoding="utf-8")
    for token in ('property="og:image"', 'name="twitter:card"', 'name="theme-color"', 'rel="canonical"', 'href="favicon.svg"'):
        assert token in html, f"index.html missing {token}"

    css = (PROJECT_DIR / "styles.css").read_text(encoding="utf-8")
    for token in ("scroll-margin-top", "overscroll-behavior: contain", "@media print", "touch-action: manipulation"):
        assert token in css, f"styles.css missing {token}"
    assert "transition: all" not in css, "styles.css contains disallowed 'transition: all'"

    print("[PASS] assets & web quality checks: og-card.png, social-post-1.png, social-preview.gif, favicon.svg, meta tags, CSS audit rules OK")


def verify_neutrality_security_and_paths() -> None:
    targets = [
        PROJECT_DIR / "index.html",
        PROJECT_DIR / "styles.css",
        PROJECT_DIR / "app.js",
        DATA_DIR / "beneficiaries.json",
        DATA_DIR / "documented_cases.json",
        DATA_DIR / "decree.json",
    ]
    for path in targets:
        text = path.read_text(encoding="utf-8")
        for pat in DISALLOWED_PARTISAN_PATTERNS:
            match = re.search(pat, text, re.IGNORECASE)
            assert not match, f"Disallowed partisan phrasing {match.group(0)!r} in {path.name}"

    app_js = (PROJECT_DIR / "app.js").read_text(encoding="utf-8")
    for pat in UNSAFE_JS_PATTERNS:
        match = re.search(pat, app_js)
        assert not match, f"Unsafe DOM/JS pattern {match.group(0)!r} found in app.js"

    local_markers = ("jj" + "mil\\", "C:\\" + "Users\\")
    for path in PROJECT_DIR.rglob("*"):
        if not path.is_file() or ".git" in path.parts or "__pycache__" in path.parts:
            continue
        if path.suffix.lower() in {".png", ".gif", ".pdf", ".pyc"}:
            continue
        text = path.read_text(encoding="utf-8")
        for marker in local_markers:
            assert marker not in text, f"Local user path leaked in {path}"

    print("[PASS] neutrality, XSS & local-path scan: clean")


def verify_http_serving() -> None:
    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return

    handler = functools.partial(QuietHandler, directory=str(PROJECT_DIR))
    with socketserver.TCPServer(("127.0.0.1", 0), handler) as httpd:
        port = httpd.server_address[1]
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            assets = [
                ("index.html", "text"),
                ("styles.css", "text"),
                ("app.js", "text"),
                ("favicon.svg", "text"),
                ("og-card.png", "binary"),
                ("social-post-1.png", "binary"),
                ("social-preview.gif", "binary"),
                ("data/beneficiaries.json", "json"),
                ("data/documented_cases.json", "json"),
                ("data/decree.json", "json"),
            ]
            for rel, kind in assets:
                url = f"http://127.0.0.1:{port}/{rel}"
                with urllib.request.urlopen(url, timeout=10) as resp:
                    assert resp.status == 200, f"{rel} returned HTTP {resp.status}"
                    raw = resp.read()
                    assert len(raw) > 0, f"{rel} returned empty body"
                    if kind == "json":
                        json.loads(raw.decode("utf-8"))
                    elif kind == "text":
                        raw.decode("utf-8")
            print(f"[PASS] local HTTP check: all {len(assets)} assets returned 200 OK")
        finally:
            httpd.shutdown()


def main() -> None:
    by_num = verify_beneficiaries()
    verify_documented_cases(by_num)
    verify_decree()
    verify_assets_and_quality()
    verify_neutrality_security_and_paths()
    verify_http_serving()
    print("[ALL PASS] Site verification complete.")


if __name__ == "__main__":
    main()
