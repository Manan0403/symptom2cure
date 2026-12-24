"""Parse Boericke's Pocket Manual (1927) monographs from cached homeoint.org pages (P3.1)."""

from __future__ import annotations

import argparse
import csv
import html
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "data" / "raw" / "homeoint" / "books" / "boericmm"
OUT_DIR = REPO_ROOT / "data" / "processed" / "boericke_mm"
ENCODING = "windows-1252"

SECTION_KEYS = {
    "mind": "mind", "head": "head", "eyes": "eyes", "ears": "ears", "ear": "ears",
    "nose": "nose", "face": "face", "mouth": "mouth", "throat": "throat",
    "stomach": "stomach", "abdomen": "abdomen", "rectum": "rectum", "stool": "stool",
    "urinary": "urinary", "urine": "urinary", "male": "male", "female": "female",
    "respiratory": "respiratory", "chest": "chest", "heart": "heart", "back": "back",
    "extremities": "extremities", "back and extremities": "back_extremities",
    "sleep": "sleep", "fever": "fever", "skin": "skin", "general": "general",
    "modalities": "modalities",
    "relationship": "relationship", "dose": "dose",
}
SECTION_RE = re.compile(r"^\s*(?P<title>[A-Za-z][A-Za-z &/'-]*?)\s*\.\-\-\s*")
ALLOWED_TAGS = {"p", "em", "strong", "br"}


@dataclass
class Run:
    text: str
    color: Optional[str]
    size: Optional[str]
    bold: bool
    italic: bool
    line_break: bool = False


@dataclass
class Block:
    runs: List[Run] = field(default_factory=list)
    anchors: List[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "".join("\n" if run.line_break else run.text for run in self.runs)


class _MonographParser(HTMLParser):
    """Small token-stream parser for Word 97 HTML with crossed formatting tags."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.fonts: List[dict] = []
        self.bold_depth = 0
        self.italic_depth = 0
        self.blocks: List[Block] = []
        self.block: Optional[Block] = None
        self.in_title = False
        self.in_body = False
        self.page_title_parts: List[str] = []

    def _style(self):
        color = size = None
        for font in self.fonts:
            if font.get("color"):
                color = font["color"].lower()
            if font.get("size"):
                size = font["size"].strip()
        return color, size

    def _ensure_block(self):
        if self.block is None:
            self.block = Block()

    def _flush(self):
        if self.block and (self.block.text.strip() or self.block.anchors):
            self.blocks.append(self.block)
        self.block = None

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "title":
            self.in_title = True
        elif tag == "body":
            self.in_body = True
        elif tag == "font":
            self.fonts.append({key.lower(): (value or "").strip() for key, value in values.items()})
        elif tag in ("b", "strong"):
            self.bold_depth += 1
        elif tag in ("i", "em"):
            self.italic_depth += 1
        elif tag == "p":
            self._flush()
            self._ensure_block()
        elif tag == "br":
            self._ensure_block()
            self.block.runs.append(Run("", None, None, False, False, line_break=True))
        elif tag == "a" and values.get("name"):
            self._ensure_block()
            self.block.anchors.append(values["name"].strip())

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        elif tag == "body":
            self.in_body = False
        elif tag == "font":
            if self.fonts:
                self.fonts.pop()
        elif tag in ("b", "strong"):
            self.bold_depth = max(0, self.bold_depth - 1)
        elif tag in ("i", "em"):
            self.italic_depth = max(0, self.italic_depth - 1)
        elif tag == "p":
            self._flush()

    def handle_data(self, data):
        if self.in_title:
            self.page_title_parts.append(data)
            return
        if not self.in_body:
            return
        self._ensure_block()
        color, size = self._style()
        self.block.runs.append(Run(data, color, size, self.bold_depth > 0,
                                   self.italic_depth > 0))


def page_blocks(path: Path) -> Tuple[List[Block], str]:
    parser = _MonographParser()
    parser.feed(path.read_bytes().decode(ENCODING, errors="replace"))
    parser.close()
    parser._flush()
    return parser.blocks, _clean_text("".join(parser.page_title_parts))


def monograph_files(raw_dir: Path = RAW_DIR) -> List[Path]:
    return sorted(path for path in raw_dir.glob("*/*.htm")
                  if path.parent.name.lower() in "abcdefghijklmnopqrstuvwxyz")


class _LetterIndex(HTMLParser):
    """Fallback abbreviation lookup from the book's own letter-page links."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.href = ""
        self.anchor_text: List[str] = []
        self.entries: Dict[str, str] = {}

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.href = dict(attrs).get("href", "") or ""
            self.anchor_text = []

    def handle_data(self, data):
        if self.href:
            self.anchor_text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.href:
            href = self.href.replace("\\", "/").lower()
            if re.fullmatch(r"[a-z]/[a-z0-9_-]+\.htm", href):
                abbrev = _clean_text("".join(self.anchor_text))
                if abbrev:
                    self.entries[href] = abbrev
            self.href = ""
            self.anchor_text = []


def abbreviations_by_path(raw_dir: Path = RAW_DIR) -> Dict[str, str]:
    mapping = {}
    for letter_page in raw_dir.glob("[a-z].htm"):
        parser = _LetterIndex()
        parser.feed(letter_page.read_bytes().decode(ENCODING, errors="replace"))
        mapping.update(parser.entries)
    return mapping


def _clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.replace("\xa0", " ")).strip()


def _title_from(block: Block) -> Tuple[str, str]:
    latin = []
    found = False
    after_break = False
    common = []
    for run in block.runs:
        if run.line_break:
            if found:
                after_break = True
            continue
        if run.size == "5" and run.color == "#800000" and run.bold:
            found = True
            latin.append(run.text)
        elif found and after_break:
            common.append(run.text)
    return _clean_text("".join(latin)), _clean_text("".join(common))


def _section_prefix(block: Block) -> Optional[Tuple[str, int]]:
    text = block.text
    match = SECTION_RE.match(text)
    if not match:
        return None
    end = match.end()
    char_styles = []
    for run in block.runs:
        if run.line_break:
            continue
        char_styles.extend([(run.color, run.bold)] * len(run.text))
    heading_styles = char_styles[:end]
    if not heading_styles or not all(color == "#ff0000" and bold for color, bold in heading_styles
                                    if color is not None):
        return None
    return _clean_text(match.group("title")), end


def _slice_runs(runs: List[Run], start: int) -> List[Run]:
    result = []
    pos = 0
    for run in runs:
        if run.line_break:
            if pos >= start:
                result.append(run)
            continue
        end = pos + len(run.text)
        if end > start:
            piece = run.text[max(0, start - pos):]
            if piece:
                result.append(Run(piece, run.color, run.size, run.bold, run.italic))
        pos = end
    return result


def _inline_html(runs: List[Run]) -> str:
    chunks = []
    active: Tuple[bool, bool] = (False, False)
    buffer = []

    def flush():
        nonlocal buffer
        if not buffer:
            return
        text = html.escape("".join(buffer), quote=False)
        bold, italic = active
        if italic:
            text = f"<em>{text}</em>"
        if bold:
            text = f"<strong>{text}</strong>"
        chunks.append(text)
        buffer = []

    for run in runs:
        if run.line_break:
            flush()
            chunks.append("<br>")
            continue
        style = (run.bold, run.italic)
        if style != active:
            flush()
            active = style
        buffer.append(run.text)
    flush()
    return "".join(chunks).strip()


def _section_key(title: str) -> str:
    return SECTION_KEYS.get(re.sub(r"\s+", " ", title.lower()).strip(), "other")


@dataclass
class Section:
    section_key: str
    section_title: str
    paragraphs: List[Tuple[List[Run], str]] = field(default_factory=list)


@dataclass
class Monograph:
    remedy_abbrev: str
    source_abbrev: str
    title: str
    common_name: str
    source_path: str
    sort_order: int
    sections: List[Section]


@dataclass
class ParseResult:
    monographs: List[Monograph]
    issues: Dict[str, List[str]]
    heading_counts: Counter


def parse_monograph(path: Path, sort_order: int = 1, fallback_abbrev: str = ""
                    ) -> Tuple[Optional[Monograph], Dict[str, List[str]], Counter]:
    blocks, page_title = page_blocks(path)
    issues: Dict[str, List[str]] = defaultdict(list)
    heading_counts: Counter = Counter()
    title_blocks = [(index, block, _title_from(block)[0])
                    for index, block in enumerate(blocks)
                    if _title_from(block)[0]]
    page_title_key = re.sub(r"\s+", " ", page_title.split(" - HOMOEOPATHIC", 1)[0]).strip().casefold()
    matching_titles = [(index, block, title) for index, block, title in title_blocks
                       if re.sub(r"\s+", " ", title).strip().casefold() == page_title_key]
    # The page <title> names the actual monograph when a source page accidentally embeds
    # the next monograph too (juni-c.htm contains the Justicia entry also present in just.htm).
    selected = next((item for item in matching_titles if item[1].anchors), None)
    if selected is None and matching_titles:
        selected = matching_titles[0]
    if selected is None:
        selected = next((item for item in reversed(title_blocks) if item[1].anchors),
                        title_blocks[-1] if title_blocks else None)
    title_index, title_block, title = selected if selected else (None, None, "")
    if title_block is None:
        issues["missing_title"].append(str(path))
        return None, issues, heading_counts
    title, common_name = _title_from(title_block)
    abbrev = title_block.anchors[0] if title_block.anchors else ""
    if not abbrev:
        title_index = blocks.index(title_block)
        abbrev = next((block.anchors[0] for block in reversed(blocks[:title_index])
                       if block.anchors), fallback_abbrev)
    if not title:
        issues["missing_latin_title"].append(str(path))
        return None, issues, heading_counts
    if not abbrev:
        issues["missing_abbreviation_anchor"].append(f"{path}: {title}")

    sections: List[Section] = []
    current: Optional[Section] = None
    general = Section("general", "General")
    next_title_index = next((index for index, block, found_title in title_blocks
                             if index > title_index and block.anchors), len(blocks))
    for block in blocks[title_index + 1:next_title_index]:
        text = _clean_text(block.text)
        if not text or text.lower() == "home" or "Copyright © Médi-T" in text or "Copyright" in text:
            continue
        if re.fullmatch(r"[A-Z](?:\s*\*\s*[A-Z]){3,}", text):
            continue

        heading = _section_prefix(block)
        body_runs = block.runs
        if heading:
            heading_title, prefix_length = heading
            key = _section_key(heading_title)
            heading_counts[heading_title] += 1
            if key == "other":
                issues["unknown_section_heading"].append(f"{path.name}: {heading_title}")
            current = Section(key, heading_title)
            sections.append(current)
            body_runs = _slice_runs(block.runs, prefix_length)
        target = current or general
        body_text = _clean_text("".join("\n" if r.line_break else r.text for r in body_runs))
        if body_text:
            target.paragraphs.append((body_runs, body_text))

    if general.paragraphs:
        sections.insert(0, general)
    if not sections:
        issues["empty_monograph"].append(f"{path}: {title}")
    source_abbrev = fallback_abbrev or abbrev
    monograph = Monograph(abbrev, source_abbrev, title, common_name, str(path.relative_to(RAW_DIR))
                          if path.is_relative_to(RAW_DIR) else path.name, sort_order, sections)
    return monograph, issues, heading_counts


def parse(raw_dir: Path = RAW_DIR) -> ParseResult:
    files = monograph_files(raw_dir)
    if not files:
        raise FileNotFoundError(f"No cached Boericke MM monographs in {raw_dir}")
    monographs = []
    issues: Dict[str, List[str]] = defaultdict(list)
    heading_counts: Counter = Counter()
    index_abbreviations = abbreviations_by_path(raw_dir)
    keys = set()
    for order, path in enumerate(files, 1):
        relative_path = path.relative_to(raw_dir).as_posix().lower()
        fallback = index_abbreviations.get(relative_path, "")
        monograph, found_issues, counts = parse_monograph(path, order, fallback)
        for kind, messages in found_issues.items():
            issues[kind].extend(messages)
        heading_counts.update(counts)
        if monograph is None:
            continue
        key = re.sub(r"[^a-z0-9]+", "", monograph.remedy_abbrev.lower())
        if key in keys:
            issues["duplicate_abbreviation"].append(f"{path}: {monograph.remedy_abbrev}")
        keys.add(key)
        monographs.append(monograph)
    return ParseResult(monographs, issues, heading_counts)


def _section_body(section: Section) -> Tuple[str, str, str]:
    paragraphs = []
    text_parts = []
    for runs, plain in section.paragraphs:
        inline = _inline_html(runs)
        if inline:
            paragraphs.append(f"<p>{inline}</p>")
        if plain:
            text_parts.append(plain)
    body_text = _clean_text(" ".join(text_parts))
    from pipeline.normalize.remedy_names import fold
    search_text = fold(body_text)
    return "".join(paragraphs), body_text, search_text


def write_outputs(result: ParseResult, out_dir: Path = OUT_DIR) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "monographs.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["monograph_key", "book_code", "remedy_abbrev", "source_abbrev",
                         "title", "common_name", "source_path", "sort_order"])
        for monograph in result.monographs:
            writer.writerow([f"BOERICKE_MM|{monograph.remedy_abbrev}", "BOERICKE_MM",
                             monograph.remedy_abbrev, monograph.source_abbrev, monograph.title,
                             monograph.common_name, monograph.source_path, monograph.sort_order])
    with (out_dir / "sections.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["monograph_key", "section_key", "section_title", "ordinal",
                         "body_html", "body_text", "search_text"])
        for monograph in result.monographs:
            key = f"BOERICKE_MM|{monograph.remedy_abbrev}"
            for ordinal, section in enumerate(monograph.sections, 1):
                body_html, body_text, search_text = _section_body(section)
                writer.writerow([key, section.section_key, section.section_title, ordinal,
                                 body_html, body_text, search_text])
    (out_dir / "report.md").write_text(render_report(result), encoding="utf-8")


def render_report(result: ParseResult) -> str:
    section_counts = Counter(section.section_key for monograph in result.monographs
                             for section in monograph.sections)
    lines = ["# Boericke Materia Medica — parse report", "",
             f"- Monographs parsed: **{len(result.monographs)}**",
             f"- Sections parsed: **{sum(section_counts.values())}**",
             f"- Missing or invalid metadata/issues: **{sum(len(v) for v in result.issues.values())}**",
             "", "## Sections", "", "| Section key | Monograph sections |", "|---|---:|"]
    lines += [f"| {key} | {count} |" for key, count in sorted(section_counts.items())]
    for kind, messages in sorted(result.issues.items()):
        lines += ["", f"## {kind} ({len(messages)})", ""]
        lines.extend(f"- {message}" for message in messages[:200])
        if len(messages) > 200:
            lines.append(f"- … {len(messages) - 200} more")
    return "\n".join(lines) + "\n"


def main() -> int:
    result = parse()
    write_outputs(result)
    print(render_report(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
