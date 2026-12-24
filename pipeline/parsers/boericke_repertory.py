"""Parse Boericke's 1927 Repertory from the cached homeoint.org HTML (Plan task P2.3).

Run `python3 -m pipeline.parsers.boericke_repertory` after P0.5. Remedy abbreviations are
preserved as printed; P2.2 owns cross-book alias resolution.
"""

from __future__ import annotations

import csv
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "data" / "raw" / "homeoint" / "books4" / "boerirep"
OUT_DIR = REPO_ROOT / "data" / "processed" / "boericke_rep"
ENCODING = "windows-1252"
REPERTORY_CODE = "BOERICKE_REP"

# The source uses heading font colours as its primary hierarchy signal.
LEVEL_BY_COLOR = {
    "#ff0000": 1,
    "#0000ff": 2,
    "#008000": 3,
    "#800000": 4,
    "#000080": 5,
}
EXPECTED_LEVEL_COUNTS = {1: 449, 2: 2210, 3: 2831, 4: 1871, 5: 598}
SEPARATOR_RE = re.compile(r"\s+--\s+")
SECTION_FILE_RE = re.compile(r"^(?P<section>[a-z]+)(?P<part>[2-9]?)$")


def normalize_key_piece(value: str) -> str:
    """Stable key normalization: NFC, collapsed whitespace, trimmed; preserve case/punctuation."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", value)).strip()


@dataclass
class Run:
    text: str
    color: Optional[str]
    size: Optional[str]
    bold: bool
    italic: bool


@dataclass
class Line:
    depth: int
    runs: List[Run] = field(default_factory=list)
    anchors: List[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return re.sub(r"\s+", " ", "".join(run.text for run in self.runs)).strip()


class _TokenStream(HTMLParser):
    """Collect source lines while tolerating the site's mis-nested FrontPage markup."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.fonts: List[dict] = []
        self.bold_depth = 0
        self.italic_depth = 0
        self.lines: List[Line] = []
        self.cur = Line(0)
        self.in_title = False

    def _style(self) -> Tuple[Optional[str], Optional[str]]:
        color = None
        size = None
        for attrs in self.fonts:
            if attrs.get("color"):
                color = attrs["color"].lower()
            if attrs.get("size"):
                size = attrs["size"].strip()
        return color, size

    def _flush(self) -> None:
        if self.cur.text or self.cur.anchors:
            self.lines.append(self.cur)
        self.cur = Line(self.depth)

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "title":
            self.in_title = True
        elif tag == "dir":
            self._flush()
            self.depth += 1
            self.cur.depth = self.depth
        elif tag in ("p", "br"):
            self._flush()
        elif tag == "font":
            font = {k.lower(): (v or "").strip() for k, v in values.items()}
            color = font.get("color", "").lower()
            # Word 97 often leaves <i> open across a line break. A new colored heading
            # begins a fresh rubric, so stale emphasis must not grade its remedy list.
            if not self.cur.text and font.get("size") == "4" and color in LEVEL_BY_COLOR:
                self.italic_depth = 0
            self.fonts.append(font)
        elif tag == "b" or tag == "strong":
            self.bold_depth += 1
        elif tag == "i" or tag == "em":
            self.italic_depth += 1
        elif tag == "a" and values.get("name"):
            self.cur.anchors.append(values["name"].strip())

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        elif tag == "dir":
            self._flush()
            self.depth = max(0, self.depth - 1)
            self.cur.depth = self.depth
        elif tag == "p":
            self._flush()
        elif tag == "font":
            if self.fonts:
                self.fonts.pop()
        elif tag in ("b", "strong"):
            self.bold_depth = max(0, self.bold_depth - 1)
        elif tag in ("i", "em"):
            self.italic_depth = max(0, self.italic_depth - 1)

    def handle_data(self, data):
        if self.in_title:
            return
        if not self.cur.runs:
            self.cur.depth = self.depth
        color, size = self._style()
        self.cur.runs.append(Run(data, color, size, self.bold_depth > 0, self.italic_depth > 0))


def page_lines(path: Path) -> List[Line]:
    parser = _TokenStream()
    parser.feed(path.read_bytes().decode(ENCODING, errors="replace"))
    parser.close()
    parser._flush()
    return parser.lines


def content_files(raw_dir: Path = RAW_DIR) -> List[Tuple[str, Path]]:
    found = []
    for path in raw_dir.glob("*.htm"):
        match = SECTION_FILE_RE.fullmatch(path.stem.lower())
        if not match or path.stem.lower() in {"index", "note"}:
            continue
        found.append((match.group("section"), path))
    return sorted(found, key=lambda row: (row[0], int(row[1].stem[len(row[0]):] or "1")))


@dataclass
class Rubric:
    rubric_key: str
    parent_key: str
    chapter: str
    main_key: str
    name: str
    path: str
    depth: int
    sort_order: int
    source_anchor: str
    source_page: str
    remedies: List[Tuple[str, int]] = field(default_factory=list)


@dataclass
class ParseResult:
    rubrics: List[Rubric]
    issues: Dict[str, List[str]]
    level_counts: Counter
    source_pages: List[str]


def split_entry(line: Line) -> Tuple[str, List[Tuple[str, int]], Optional[int], str]:
    """Return heading, remedies/grades, heading level, and source anchor."""
    styled = []
    pending_space = False
    for run in line.runs:
        for char in run.text:
            if char.isspace():
                if styled:
                    pending_space = True
                continue
            if pending_space:
                styled.append((" ", run))
                pending_space = False
            styled.append((char, run))
    raw = "".join(char for char, _ in styled)
    match = SEPARATOR_RE.search(raw)
    heading_text = raw[:match.start()].strip() if match else raw
    boundary = match.start() if match else len(raw)
    level = None
    for _, run in styled[:boundary]:
        if run.size == "4" and run.color in LEVEL_BY_COLOR:
            level = LEVEL_BY_COLOR[run.color]
            break

    remedies = []
    if match:
        # Slice the styled character stream at the text separator, then grade each
        # comma-delimited remedy from its own italic markup.
        chars = [(char, run.italic) for char, run in styled[match.end():]]
        token = []
        for char, italic in chars + [(",", False)]:
            if char == ",":
                text = re.sub(r"\s+", " ", "".join(c for c, _ in token)).strip()
                if text:
                    is_italic = any(style and c.isalpha() for c, style in token)
                    remedies.append((text, 2 if is_italic else 1))
                token = []
            else:
                token.append((char, italic))
    return heading_text, remedies, level, line.anchors[0] if line.anchors else ""


def parse(raw_dir: Path = RAW_DIR) -> ParseResult:
    files = content_files(raw_dir)
    if not files:
        raise FileNotFoundError(f"No cached Boericke Repertory section pages in {raw_dir}")

    rubrics: List[Rubric] = []
    issues: Dict[str, List[str]] = defaultdict(list)
    level_counts: Counter = Counter()
    source_pages = [path.name for _, path in files]
    seen_keys = set()
    by_section: Dict[str, dict] = {}

    for section, path in files:
        lines = page_lines(path)
        state = by_section.get(section)
        if state is None:
            title = next((line.text for line in lines
                          if any(run.size == "5" and run.color == "#ff0000" for run in line.runs)),
                         section.upper())
            root_key = f"{REPERTORY_CODE}|{section}"
            root = Rubric(root_key, "", section, "", title, title, 0,
                          len(rubrics) + 1, "", path.name)
            rubrics.append(root)
            seen_keys.add(root_key)
            state = {"root": root, "stack": [(0, root)], "pending_anchor": ""}
            by_section[section] = state

        stack: List[Tuple[int, Rubric]] = state["stack"]
        for line in lines:
            if line.anchors:
                state["pending_anchor"] = line.anchors[0]
            if not line.text or "Copyright" in line.text or "Presented by" in line.text:
                continue
            heading, remedies, level, inline_anchor = split_entry(line)
            if level is None:
                continue
            level_counts[level] += 1
            if not heading:
                issues["empty_heading"].append(f"{path.name}: {line.text[:100]}")
                continue

            while len(stack) > 1 and stack[-1][0] >= level:
                stack.pop()
            parent_level, parent = stack[-1]
            if level > parent_level + 1:
                issues["skipped_heading_level"].append(
                    f"{path.name}: {heading[:80]} (L{level} attached beneath L{parent_level})")
            name = normalize_key_piece(heading)
            parts = [section, *parent.path.split(" > ")[1:], name] if parent.depth else [section, name]
            key = REPERTORY_CODE + "|" + ">".join(normalize_key_piece(piece) for piece in parts)
            if key in seen_keys:
                suffix = 2
                while f"{key}#{suffix}" in seen_keys:
                    suffix += 1
                issues["duplicate_path"].append(f"{section}: {heading} (stored as #{suffix})")
                key = f"{key}#{suffix}"
            seen_keys.add(key)
            main_key = name if level == 1 else parent.main_key
            path_parts = [parent.path, name] if parent.depth else [parent.name, name]
            full_path = " > ".join(path_parts)
            rubric = Rubric(key, parent.rubric_key, section, main_key, name, full_path,
                            level, len(rubrics) + 1,
                            inline_anchor or state["pending_anchor"], path.name, remedies)
            rubrics.append(rubric)
            stack.append((level, rubric))
            state["pending_anchor"] = ""

    return ParseResult(rubrics, issues, level_counts, source_pages)


def write_outputs(result: ParseResult, out_dir: Path = OUT_DIR) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "rubrics.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["rubric_key", "parent_key", "chapter", "main_key", "name", "path",
                         "depth", "sort_order", "see_also", "source_page", "source_anchor"])
        for row in result.rubrics:
            writer.writerow([row.rubric_key, row.parent_key, row.chapter, row.main_key, row.name,
                             row.path, row.depth, row.sort_order, "", row.source_page, row.source_anchor])
    with (out_dir / "rubric_remedies.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["rubric_key", "remedy_abbrev", "grade"])
        for rubric in result.rubrics:
            for abbrev, grade in rubric.remedies:
                writer.writerow([rubric.rubric_key, abbrev, grade])
    (out_dir / "report.md").write_text(render_report(result), encoding="utf-8")


def render_report(result: ParseResult) -> str:
    links = sum(len(row.remedies) for row in result.rubrics)
    out = ["# Boericke Repertory — parse report", "",
           f"- Source pages: **{len(result.source_pages)}**",
           f"- Rubrics including section roots: **{len(result.rubrics)}**",
           f"- Rubric–remedy links: **{links}**",
           f"- Remedy grades: grade 2: {sum(g == 2 for r in result.rubrics for _, g in r.remedies)}, "
           f"grade 1: {sum(g == 1 for r in result.rubrics for _, g in r.remedies)}",
           "", "## Heading counts by source level", "", "| Level | Parsed | Expected | Within ±5% |",
           "|---:|---:|---:|:---:|"]
    for level, expected in EXPECTED_LEVEL_COUNTS.items():
        actual = result.level_counts[level]
        ok = abs(actual - expected) <= expected * 0.05
        out.append(f"| {level} | {actual} | {expected} | {'yes' if ok else '**no**'} |")
    out += ["", "## Source pages", "", ", ".join(result.source_pages)]
    for kind, entries in sorted(result.issues.items()):
        out += ["", f"## {kind} ({len(entries)})", ""]
        out.extend(f"- {entry}" for entry in entries[:200])
        if len(entries) > 200:
            out.append(f"- … {len(entries) - 200} more")
    return "\n".join(out) + "\n"


def main() -> int:
    result = parse()
    write_outputs(result)
    print(render_report(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
