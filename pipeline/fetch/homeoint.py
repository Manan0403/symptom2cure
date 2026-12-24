"""
Polite downloader for the homeoint.org books used by Symptom2Cure (Plan task P0.5).

Downloads every page of the five sources into a local cache so that the rest of the
pipeline (parsers, loaders) never needs the network:

    data/raw/homeoint/<same path as on the site>      raw HTML bytes, unchanged
    data/raw/homeoint/_manifest.csv                    one row per page

Usage (from the repository root):

    python3 pipeline/fetch/homeoint.py                 # all five sources
    python3 pipeline/fetch/homeoint.py --only KENT     # one source
    python3 pipeline/fetch/homeoint.py --max-pages 20  # quick trial run

Re-running is safe: pages already in the cache are not downloaded again (use --refresh to
force). Only the Python standard library is used, so no pip install is needed.

Source structures are documented in "Symptom2Cure — Data Source Specification.md".
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import os
import re
import sys
import time
import urllib.error
import urllib.request
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Pattern, Tuple
from urllib.parse import urljoin, urldefrag, urlsplit, urlunsplit

SITE_HOST = "www.homeoint.org"
SITE_ROOT = f"http://{SITE_HOST}/"
ENCODING = "windows-1252"
USER_AGENT = (
    "Symptom2Cure-academic-pipeline/0.1 "
    "(university MakerFest project; https://github.com/Manan0403/symptom2cure)"
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CACHE = REPO_ROOT / "data" / "raw" / "homeoint"
MANIFEST_NAME = "_manifest.csv"


# --------------------------------------------------------------------------------------
# Source definitions
# --------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Source:
    code: str
    title: str
    seeds: Tuple[str, ...]           # site paths to start from
    allow: Tuple[str, ...]           # regexes on the lower-cased site path; only these are fetched
    expected_min: Dict[str, int] = field(default_factory=dict)  # label -> minimum count (sanity check)
    count_patterns: Dict[str, str] = field(default_factory=dict)  # label -> regex for counting

    def compiled(self) -> List[Pattern[str]]:
        return [re.compile(p) for p in self.allow]


SOURCES: Tuple[Source, ...] = (
    Source(
        code="KENT",
        title="Kent, Repertory of the Homoeopathic Materia Medica",
        seeds=("/books/kentrep/index.htm", "/books/kentrep/kentreme.htm"),
        # Chapter TOC pages live in books/kentrep/; content pages (kentNNNN.htm) are spread over
        # books/kentrep/ and books/kentrep1..3/ (Data Source Spec §2.1).
        allow=(
            r"^/books/kentrep/[a-z]+\.htm$",
            r"^/books/kentrep[0-9]?/kent\d{4}\.htm$",
        ),
        expected_min={"content pages (kentNNNN.htm)": 285},
        count_patterns={"content pages (kentNNNN.htm)": r"/kent\d{4}\.htm$"},
    ),
    Source(
        code="BOERICKE_REP",
        title="O.E. Boericke, Repertory (1927)",
        seeds=("/books4/boerirep/index.htm", "/books4/boerirep/note.htm"),
        # 25 sections, some continued on <stem>2.htm / <stem>3.htm — found by following links.
        allow=(r"^/books4/boerirep/[a-z0-9]+\.htm$",),
        expected_min={"section pages": 31},
        count_patterns={"section pages": r"^/books4/boerirep/(?!index|note)[a-z0-9]+\.htm$"},
    ),
    Source(
        code="BOERICKE_MM",
        title="W. Boericke, Pocket Manual of Homoeopathic Materia Medica, 9th ed.",
        seeds=(
            "/books/boericmm/index.htm",
            "/books/boericmm/remedies.htm",
            "/books/boericmm/preface.htm",
        ),
        allow=(
            r"^/books/boericmm/([a-z]|index|remedies|preface)\.htm$",
            r"^/books/boericmm/[a-z]/[^/]+\.htm$",
        ),
        expected_min={"monographs": 688},
        count_patterns={"monographs": r"^/books/boericmm/[a-z]/[^/]+\.htm$"},
    ),
    Source(
        code="KENT_LECT",
        title="Kent, Lectures on Homoeopathic Materia Medica",
        seeds=("/books3/kentmm/index.htm",),
        allow=(r"^/books3/kentmm/[^/]+\.htm$",),
        expected_min={"lecture pages": 180},
        count_patterns={"lecture pages": r"^/books3/kentmm/(?!index)[^/]+\.htm$"},
    ),
    Source(
        code="ALLEN_KEY",
        title="H.C. Allen, Keynotes and Characteristics",
        seeds=("/books/allkeyn/index.htm",),
        allow=(r"^/books/allkeyn/[^/]+\.htm$",),
        expected_min={"keynote files (allkey*.htm)": 12},
        count_patterns={"keynote files (allkey*.htm)": r"^/books/allkeyn/allkey(?!pr)[^/]*\.htm$"},
    ),
)

SOURCES_BY_CODE = {s.code: s for s in SOURCES}


# --------------------------------------------------------------------------------------
# URL helpers (pure functions — unit tested)
# --------------------------------------------------------------------------------------

class _LinkParser(HTMLParser):
    """Collects href/src targets of <a>, <frame> and <iframe>. Tolerates broken HTML."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: List[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:  # noqa: ANN001
        attr = {"a": "href", "frame": "src", "iframe": "src"}.get(tag)
        if not attr:
            return
        for name, value in attrs:
            if name == attr and value:
                self.links.append(value.strip())


def extract_links(html_text: str) -> List[str]:
    parser = _LinkParser()
    try:
        parser.feed(html_text)
        parser.close()
    except Exception:  # pragma: no cover - HTMLParser is very tolerant; belt and braces
        pass
    return parser.links


def normalize_url(href: str, base_url: str) -> Optional[str]:
    """Resolve href against base_url; return an absolute http://www.homeoint.org/... URL
    without fragment or query, or None if it points elsewhere / is not a page."""
    if not href or href.startswith(("mailto:", "javascript:", "#")):
        return None
    absolute, _frag = urldefrag(urljoin(base_url, href))
    parts = urlsplit(absolute)
    host = parts.netloc.lower()
    if host not in ("homeoint.org", "www.homeoint.org"):
        return None
    path = parts.path
    if not path.lower().endswith((".htm", ".html")):
        return None
    return urlunsplit(("http", SITE_HOST, path, "", ""))


def site_path(url: str) -> str:
    return urlsplit(url).path


def is_allowed(url: str, patterns: Iterable[Pattern[str]]) -> bool:
    path = site_path(url).lower()
    return any(p.search(path) for p in patterns)


def cache_path_for(url: str, cache_dir: Path) -> Path:
    """Map a site URL to a file under cache_dir, refusing anything that escapes it."""
    rel = site_path(url).lstrip("/")
    target = (cache_dir / rel).resolve()
    root = cache_dir.resolve()
    if root != target and root not in target.parents:
        raise ValueError(f"unsafe path from URL: {url}")
    return target


# --------------------------------------------------------------------------------------
# Fetching
# --------------------------------------------------------------------------------------

@dataclass
class PageResult:
    source: str
    url: str
    path: str
    status: str          # "downloaded" | "cached" | "failed"
    http_status: str
    bytes: int
    sha256: str
    fetched_at: str
    error: str = ""


class Fetcher:
    def __init__(self, delay: float, retries: int = 3, timeout: float = 30.0) -> None:
        self.delay = delay
        self.retries = retries
        self.timeout = timeout
        self._last_request = 0.0

    def get(self, url: str) -> Tuple[int, bytes]:
        last_error: Optional[Exception] = None
        for attempt in range(1, self.retries + 1):
            wait = self.delay - (time.monotonic() - self._last_request)
            if wait > 0:
                time.sleep(wait)
            self._last_request = time.monotonic()
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    return response.status, response.read()
            except urllib.error.HTTPError as exc:
                if exc.code == 404:
                    return 404, b""
                last_error = exc
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
                last_error = exc
            time.sleep(min(30.0, 2.0 ** attempt))  # back off before retrying
        raise RuntimeError(f"giving up on {url}: {last_error}")


def crawl_source(
    source: Source,
    cache_dir: Path,
    fetcher: Fetcher,
    refresh: bool = False,
    max_pages: Optional[int] = None,
    log=print,
) -> List[PageResult]:
    patterns = source.compiled()
    queue = deque(normalize_url(s, SITE_ROOT) for s in source.seeds)
    seen = set()
    results: List[PageResult] = []
    downloaded = 0
    started = time.monotonic()

    while queue:
        url = queue.popleft()
        if url is None:
            continue
        key = site_path(url).lower()
        if key in seen or not is_allowed(url, patterns):
            continue
        seen.add(key)
        if max_pages is not None and len(results) >= max_pages:
            break

        target = cache_path_for(url, cache_dir)
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        body: Optional[bytes] = None
        status, http_status, error = "cached", "", ""

        if target.exists() and not refresh:
            body = target.read_bytes()
        else:
            try:
                code, data = fetcher.get(url)
                http_status = str(code)
                if code == 200:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    tmp = target.with_suffix(target.suffix + ".part")
                    tmp.write_bytes(data)
                    os.replace(tmp, target)
                    body, status = data, "downloaded"
                    downloaded += 1
                else:
                    status, error = "failed", f"HTTP {code}"
            except Exception as exc:  # network trouble after retries
                status, error = "failed", str(exc)

        results.append(
            PageResult(
                source=source.code,
                url=url,
                path=str(target.relative_to(cache_dir.resolve())) if body is not None else "",
                status=status,
                http_status=http_status,
                bytes=len(body) if body is not None else 0,
                sha256=hashlib.sha256(body).hexdigest() if body is not None else "",
                fetched_at=now,
                error=error,
            )
        )

        if body is not None:
            for href in extract_links(body.decode(ENCODING, errors="replace")):
                nxt = normalize_url(href, url)
                if nxt and site_path(nxt).lower() not in seen and is_allowed(nxt, patterns):
                    queue.append(nxt)

        if len(results) % 25 == 0:
            elapsed = time.monotonic() - started
            log(
                f"  [{source.code}] {len(results)} pages ({downloaded} downloaded, "
                f"{len(queue)} queued, {elapsed / 60:.1f} min)"
            )

    return results


# --------------------------------------------------------------------------------------
# Manifest + summary
# --------------------------------------------------------------------------------------

MANIFEST_FIELDS = [
    "source", "url", "path", "status", "http_status", "bytes", "sha256", "fetched_at", "error",
]


def write_manifest(cache_dir: Path, results: List[PageResult], only: Optional[List[str]]) -> Path:
    """Write the manifest, keeping rows of sources that were not crawled this time."""
    manifest = cache_dir / MANIFEST_NAME
    kept: List[Dict[str, str]] = []
    if only and manifest.exists():
        with manifest.open(newline="", encoding="utf-8") as fh:
            kept = [row for row in csv.DictReader(fh) if row["source"] not in only]
    cache_dir.mkdir(parents=True, exist_ok=True)
    with manifest.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=MANIFEST_FIELDS)
        writer.writeheader()
        writer.writerows(kept)
        for r in results:
            writer.writerow({k: getattr(r, k) for k in MANIFEST_FIELDS})
    return manifest


def check_expectations(source: Source, results: List[PageResult]) -> List[str]:
    problems = []
    ok_paths = ["/" + r.path.replace(os.sep, "/") for r in results if r.status != "failed"]
    for label, minimum in source.expected_min.items():
        pattern = re.compile(source.count_patterns[label])
        count = sum(1 for p in ok_paths if pattern.search(p.lower()))
        if count < minimum:
            problems.append(f"{source.code}: only {count} {label}, expected at least {minimum}")
    return problems


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="+", choices=sorted(SOURCES_BY_CODE), help="crawl only these sources")
    ap.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE)
    ap.add_argument("--delay", type=float, default=1.0, help="seconds between requests (min 1.0)")
    ap.add_argument("--refresh", action="store_true", help="re-download pages already in the cache")
    ap.add_argument("--max-pages", type=int, help="stop each source after N pages (trial runs)")
    args = ap.parse_args(argv)

    selected = [SOURCES_BY_CODE[c] for c in (args.only or SOURCES_BY_CODE)]
    fetcher = Fetcher(delay=max(1.0, args.delay))  # never faster than 1 request/second
    all_results: List[PageResult] = []
    problems: List[str] = []

    print(f"Cache: {args.cache_dir}")
    for source in selected:
        print(f"\n== {source.code}: {source.title}")
        results = crawl_source(source, args.cache_dir, fetcher, args.refresh, args.max_pages)
        all_results.extend(results)
        counts = {s: sum(1 for r in results if r.status == s) for s in ("downloaded", "cached", "failed")}
        print(f"   {len(results)} pages: {counts['downloaded']} downloaded, "
              f"{counts['cached']} already cached, {counts['failed']} failed")
        for r in results:
            if r.status == "failed":
                print(f"   FAILED {r.url}  ({r.error})")
        if args.max_pages is None:
            problems.extend(check_expectations(source, results))

    manifest = write_manifest(args.cache_dir, all_results, args.only)
    failed = sum(1 for r in all_results if r.status == "failed")
    print(f"\nManifest: {manifest}")
    print(f"TOTAL: {len(all_results)} pages, {failed} failed")
    for p in problems:
        print(f"WARNING: {p}")
    if failed or problems:
        print("Some pages are missing. Re-run the same command; cached pages are skipped.")
        return 1
    print("All sources complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
