"""Tests for pipeline/fetch/homeoint.py — no network access (AGENTS.md §6)."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fetch"))
import homeoint as h  # noqa: E402


# ---------- pure helpers ----------

def test_normalize_url_resolves_relative_and_strips_fragment():
    base = "http://www.homeoint.org/books/kentrep/kenthear.htm"
    assert h.normalize_url("../kentrep1/kent0320.htm#P321", base) == \
        "http://www.homeoint.org/books/kentrep1/kent0320.htm"


def test_normalize_url_unifies_host_and_scheme():
    base = "https://homeoint.org/books/boericmm/index.htm"
    assert h.normalize_url("a.htm", base) == "http://www.homeoint.org/books/boericmm/a.htm"


@pytest.mark.parametrize("href", [
    "mailto:x@y.z", "#top", "javascript:void(0)", "image1.jpg",
    "http://www.homeopathyhome.com/index.htm",
])
def test_normalize_url_rejects_non_pages_and_other_sites(href):
    assert h.normalize_url(href, "http://www.homeoint.org/books/kentrep/index.htm") is None


def test_extract_links_handles_uppercase_attrs_frames_and_broken_nesting():
    html = (
        '<frameset><frame src="../books.htm"></frameset>'
        '<b><p>OPEN </b>(<a HREF="kent0185.htm#OPENING">See Pain</a>)</p>'
        "<a href='x.htm'>x</a><i><font COLOR=\"#0000ff\">unclosed"
    )
    assert h.extract_links(html) == ["../books.htm", "kent0185.htm#OPENING", "x.htm"]


@pytest.mark.parametrize("code,path,allowed", [
    ("KENT", "/books/kentrep/kentmind.htm", True),
    ("KENT", "/books/kentrep/kent0000.htm", True),
    ("KENT", "/books/kentrep3/kent1420.htm", True),
    ("KENT", "/medi-t/winbooks.htm", False),
    ("BOERICKE_REP", "/books4/boerirep/respiratory3.htm", True),
    ("BOERICKE_REP", "/books/boericmm/index.htm", False),
    ("BOERICKE_MM", "/books/boericmm/a/acon.htm", True),
    ("BOERICKE_MM", "/books/boericke/index.htm", False),   # Norwegian edition
    ("KENT_LECT", "/books3/kentmm/acon.htm", True),
    ("ALLEN_KEY", "/books/allkeyn/allkeyaa.htm", True),
    ("ALLEN_KEY", "/books/bjain/index.htm", False),
])
def test_source_allow_patterns(code, path, allowed):
    src = h.SOURCES_BY_CODE[code]
    assert h.is_allowed("http://www.homeoint.org" + path, src.compiled()) is allowed


def test_cache_path_cannot_escape_cache_dir(tmp_path):
    ok = h.cache_path_for("http://www.homeoint.org/books/a.htm", tmp_path)
    assert ok == (tmp_path / "books" / "a.htm").resolve()
    with pytest.raises(ValueError):
        h.cache_path_for("http://www.homeoint.org/../../etc/passwd.htm", tmp_path / "sub")


# ---------- end-to-end crawl against a fake site ----------

FAKE_SITE = {
    "/books4/boerirep/index.htm": '<a href="note.htm">n</a><a href="ears.htm">e</a>'
                                   '<a href="respiratory.htm">r</a>'
                                   '<a href="../../books/boericmm/index.htm">mm</a>',
    "/books4/boerirep/note.htm": '<a href="index.htm">main</a>',
    "/books4/boerirep/ears.htm": '<a href="#pain">pain</a><a href="index.htm">main</a>',
    # continuation page only reachable from the section TOC (Data Spec §3.1)
    "/books4/boerirep/respiratory.htm": '<a href="respiratory2.htm#cough">COUGH</a>',
    "/books4/boerirep/respiratory2.htm": '<a href="missing.htm">gone</a>',
}


class FakeFetcher:
    def __init__(self, site):
        self.site = site
        self.requests = []

    def get(self, url):
        path = h.site_path(url)
        self.requests.append(path)
        if path in self.site:
            return 200, self.site[path].encode("windows-1252")
        return 404, b""


def test_crawl_follows_links_within_source_and_caches(tmp_path):
    src = h.SOURCES_BY_CODE["BOERICKE_REP"]
    fake = FakeFetcher(FAKE_SITE)
    results = h.crawl_source(src, tmp_path, fake, log=lambda *_: None)

    by_path = {h.site_path(r.url): r for r in results}
    assert set(by_path) == {
        "/books4/boerirep/index.htm", "/books4/boerirep/note.htm", "/books4/boerirep/ears.htm",
        "/books4/boerirep/respiratory.htm", "/books4/boerirep/respiratory2.htm",
        "/books4/boerirep/missing.htm",
    }
    assert "/books/boericmm/index.htm" not in fake.requests          # other source not crawled
    assert by_path["/books4/boerirep/missing.htm"].status == "failed"
    assert (tmp_path / "books4" / "boerirep" / "respiratory2.htm").exists()
    assert fake.requests.count("/books4/boerirep/index.htm") == 1      # no duplicate fetches

    # second run: everything already cached, only the missing page is retried
    fake2 = FakeFetcher(FAKE_SITE)
    results2 = h.crawl_source(src, tmp_path, fake2, log=lambda *_: None)
    assert fake2.requests == ["/books4/boerirep/missing.htm"]
    assert sum(r.status == "cached" for r in results2) == 5


def test_manifest_keeps_other_sources_when_using_only(tmp_path):
    def row(source, url):
        return h.PageResult(source, url, "p", "cached", "", 1, "x", "t")

    h.write_manifest(tmp_path, [row("KENT", "u1"), row("BOERICKE_MM", "u2")], only=None)
    h.write_manifest(tmp_path, [row("KENT", "u3")], only=["KENT"])
    with (tmp_path / h.MANIFEST_NAME).open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert sorted((r["source"], r["url"]) for r in rows) == [("BOERICKE_MM", "u2"), ("KENT", "u3")]


def test_expectation_check_reports_short_counts():
    src = h.SOURCES_BY_CODE["BOERICKE_REP"]
    few = [h.PageResult("BOERICKE_REP", "u", "books4/boerirep/ears.htm", "downloaded", "200", 1, "x", "t")]
    problems = h.check_expectations(src, few)
    assert problems and "only 1 section pages" in problems[0]
