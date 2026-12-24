"""Parse Kent's Repertory from the cached homeoint.org pages (Plan tasks P1.2 + P1.3).

Input  (from pipeline/fetch/homeoint.py):  data/raw/homeoint/books/kentrep*/...
Output (all chapters; the loader applies kent_scope.yaml):
    data/processed/kent/remedies.csv         canonical_abbrev, full_name, alias_norm
    data/processed/kent/rubrics.csv          rubric_key, parent_key, chapter, main_key, name, path,
                                              depth, sort_order, see_also, source_page
    data/processed/kent/rubric_remedies.csv  rubric_key, remedy_abbrev, grade   (3 = bold … 1 = plain)
    data/processed/kent/report.md            counts + every anomaly the parser corrected or skipped

Run:   python3 -m pipeline.parsers.kent_repertory

Source format: "Symptom2Cure — Data Source Specification.md" §2. In short:
  * all content pages are ONE stream; `<dir>` nesting gives the hierarchy (base depth 2 = main rubric)
  * output hierarchy: depth 0 = the chapter itself (e.g. "VERTIGO", carrying chapter-wide remedies),
    depth 1 = main rubrics (e.g. "PAIN, headache in general"), depth 2+ = sub-rubrics
  * file kentNNNN.htm holds book pages NNNN…NNNN+5, but its last page is repeated as the first
    page of the next file: each file OWNS only pages NNNN…NNNN+4 (kent0000: pages 1–4)
  * each book page starts with a running header between two "----------" lines: skipped, but its
    "CHAPTER p. N" line gives the current chapter and page
  * a line is "rubric text : remedy, remedy, …"; grade = colour of the remedy (red 3, blue 2, plain 1)
  * a line whose first word is ALL CAPITALS is a main rubric, even if the HTML nests it deeper
    (13 such cases in the book, caused by a missing </dir>) — listed in the report
"""

from __future__ import annotations

import csv
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pipeline.normalize.remedy_names import alias_norm  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "data" / "raw" / "homeoint" / "books"
OUT_DIR = REPO_ROOT / "data" / "processed" / "kent"
ENCODING = "windows-1252"
BASE_DEPTH = 2                       # pages wrap everything in <dir><dir>

RED, BLUE = "#ff0000", "#0000ff"
GRADE_BY_COLOR = {RED: 3, BLUE: 2}
SEPARATOR = " : "
HEADER_RE = re.compile(r"^(?P<chapter>[A-Z][A-Z ]+?) p\. (?P<page>\d+)$")
MAIN_RE = re.compile(r"^([A-ZÆŒ][A-ZÆŒ\-']+(?: [A-ZÆŒ][A-ZÆŒ\-']+)*)(?=[ ,(:]|$)")
SEE_RE = re.compile(r"\s*\((See\b[^)]*)\)\s*$")

# Body locations Kent prints as capitalised sub-headings (bold), each followed by its own
# modalities. Used for one repair only: a location must not end up INSIDE another location.
LOCATION_WORDS = {
    "Brain", "Forehead", "Occiput", "Sides", "Side", "Temples", "Temple", "Vertex", "Sinciput",
    "Scalp", "Bones", "Upper", "Lower", "Shoulder", "Shoulders", "Arm", "Arms", "Upper arm",
    "Elbow", "Forearm", "Wrist", "Hand", "Hands", "Fingers", "Thumb", "Hip", "Hips", "Thigh",
    "Thighs", "Knee", "Knees", "Leg", "Legs", "Calf", "Calves", "Ankle", "Ankles", "Foot", "Feet",
    "Heel", "Heels", "Sole", "Soles", "Toes", "Joints", "Nates",
}
CAPITALISED_RE = re.compile(r"^[A-Z][a-zæœ]")


def is_location(name: str) -> bool:
    first = re.split(r"[ ,]", name, maxsplit=1)[0]
    return first in LOCATION_WORDS


# ----------------------------------------------------------------------------- tokenizer

@dataclass
class Segment:
    text: str
    color: Optional[str]


@dataclass
class Line:
    depth: int
    segments: List[Segment] = field(default_factory=list)

    @property
    def text(self) -> str:
        return re.sub(r"\s+", " ", "".join(s.text for s in self.segments)).strip()


class _LineParser(HTMLParser):
    """Splits a page into lines (<p>, <br>, <dir> boundaries), keeping the font colour of every
    piece of text. Tolerates the mis-nested FrontPage/Word-97 HTML."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)   # &#140; -> Œ (HTML5 windows-1252 rule)
        self.depth = 0
        self.fonts: List[Optional[str]] = []
        self.lines: List[Line] = []
        self.cur = Line(0)
        self.in_title = False

    def _color(self) -> Optional[str]:
        for c in reversed(self.fonts):
            if c:
                return c
        return None

    def _flush(self) -> None:
        if self.cur.text:
            self.lines.append(self.cur)
        self.cur = Line(self.depth)

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self.in_title = True
        elif tag == "dir":
            self._flush(); self.depth += 1; self.cur.depth = self.depth
        elif tag in ("p", "br"):
            self._flush()
        elif tag == "font":
            color = dict(attrs).get("color")
            self.fonts.append(color.lower() if color else None)

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        elif tag == "dir":
            self._flush(); self.depth = max(0, self.depth - 1); self.cur.depth = self.depth
        elif tag == "p":
            self._flush()
        elif tag == "font" and self.fonts:
            self.fonts.pop()

    def handle_data(self, data):
        if self.in_title:
            return
        if not self.cur.text:
            self.cur.depth = self.depth
        self.cur.segments.append(Segment(data, self._color()))


def page_lines(path: Path) -> List[Line]:
    p = _LineParser()
    p.feed(path.read_bytes().decode(ENCODING, errors="replace"))
    p.close()
    p._flush()
    return p.lines


# ----------------------------------------------------------------------------- remedies list

def parse_remedy_list(path: Path) -> List[Tuple[str, str]]:
    """kentreme.htm lines 'Acon.---------- Aconitum Napellus' -> [(abbrev, full_name)]."""
    out = []
    for line in page_lines(path):
        m = re.match(r"^(\S.*?)-{5,}\s*(.+)$", line.text)
        if m:
            abbrev, name = m.group(1).strip(), m.group(2).strip().rstrip(".").strip()
            out.append((abbrev, name))
    return out


# ----------------------------------------------------------------------------- rubric lines

def split_remedies(line: Line) -> Tuple[str, List[Tuple[str, int]]]:
    """Return (rubric text, [(remedy token, grade)]) for one line."""
    # character-level colour map
    chars: List[Tuple[str, Optional[str]]] = []
    for seg in line.segments:
        for ch in seg.text:
            chars.append((ch, seg.color))
    raw = "".join(c for c, _ in chars)
    raw_norm = re.sub(r"\s", " ", raw)
    idx = raw_norm.find(SEPARATOR)
    if idx < 0:
        return re.sub(r"\s+", " ", raw).strip(), []

    name = re.sub(r"\s+", " ", raw[:idx]).strip()
    remedies: List[Tuple[str, int]] = []
    start = idx + len(SEPARATOR)
    token_chars: List[Tuple[str, Optional[str]]] = []
    for ch, color in chars[start:] + [(",", None)]:
        if ch == ",":
            text = re.sub(r"\s+", " ", "".join(c for c, _ in token_chars)).strip()
            if text:
                first_color = next((col for c, col in token_chars if c.isalpha()), None)
                remedies.append((text, GRADE_BY_COLOR.get(first_color, 1)))
            token_chars = []
        else:
            token_chars.append((ch, color))
    return name, remedies


def content_files(raw_dir: Path) -> List[Path]:
    files = list(raw_dir.glob("kentrep*/kent[0-9][0-9][0-9][0-9].htm"))
    return sorted(files, key=lambda p: int(p.stem[4:]))


@dataclass
class Rubric:
    key: str
    parent_key: Optional[str]
    chapter: str
    main_key: str
    name: str
    path: str
    depth: int
    sort_order: int
    see_also: str
    source_page: str
    remedies: List[Tuple[str, int]]
    parts: List[str] = field(default_factory=list)   # path components, chapter first
    html_depth: int = 0                              # nesting as written in the HTML


@dataclass
class ParseResult:
    rubrics: List[Rubric]
    remedies: List[Tuple[str, str]]
    issues: Dict[str, List[str]]
    unresolved: Counter
    unresolved_context: Counter


CURATED_ALIASES = REPO_ROOT / "data" / "curated" / "remedy_aliases.csv"

# Suggestions for abbreviations printed in Kent's rubrics but missing from Kent's own remedy list.
# NOT applied automatically: they go to unresolved_remedies.csv for the BHMS doctor, whose
# decisions are copied into data/curated/remedy_aliases.csv (source_code KENT).
KENT_SUGGESTIONS = {
    "bism": ("Bism-ox.", "only Bismuth in Kent's list is Bismuthum Oxidum"),
    "chen-a": ("Chen-an.", "likely misprint of Chen-an. (Chenopodium anthelminticum); the team's earlier CSV used this"),
    "gent": ("Gent-l.", "ambiguous: Kent lists Gent-c. (cruciata) and Gent-l. (lutea)"),
    "ir-f": ("Ir-fl.", "ambiguous: Kent lists Ir-fl. (florentina) and Ir-fœ. (fœtidissima)"),
    "cund": ("Cund.", "Condurango — not in Kent's list; add as a new remedy"),
    "cocaine": ("Cocain-m.", "Kent lists Cocainum muriaticum; or add 'Cocaine' as a new remedy"),
}


def load_curated_aliases(path: Path = CURATED_ALIASES) -> List[dict]:
    """Rows of data/curated/remedy_aliases.csv that apply to Kent (source_code KENT or ANY).
    Columns: source_code, alias, canonical_abbrev, full_name (only for new remedies), decided_by, note"""
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as fh:
        return [r for r in csv.DictReader(fh) if r.get("source_code", "").strip() in ("KENT", "ANY")]


def parse(raw_dir: Path = RAW_DIR, curated: Optional[List[dict]] = None) -> ParseResult:
    remedy_list = parse_remedy_list(raw_dir / "kentrep" / "kentreme.htm")
    by_norm: Dict[str, str] = {}
    for abbrev, _name in remedy_list:
        by_norm.setdefault(alias_norm(abbrev), abbrev)
    known = {a for a, _ in remedy_list}
    for row in (load_curated_aliases() if curated is None else curated):
        canon = row["canonical_abbrev"].strip()
        if canon not in known:                        # doctor decided: a remedy Kent's list lacks
            remedy_list.append((canon, row.get("full_name", "").strip() or canon))
            known.add(canon)
            by_norm.setdefault(alias_norm(canon), canon)
        by_norm[alias_norm(row["alias"])] = canon

    issues: Dict[str, List[str]] = defaultdict(list)
    unresolved: Counter = Counter()
    unresolved_context: Counter = Counter()
    rubrics: List[Rubric] = []
    keys = set()

    chapter: Optional[str] = None
    page = ""
    in_header = False
    header_lines: List[str] = []
    stack: List[Rubric] = []                # open ancestors, by html_depth (strictly increasing)
    last_child: Dict[str, str] = {}         # parent key -> name of its latest child
    roots: Dict[str, Rubric] = {}           # chapter -> its root rubric (depth 0)

    def resolve(tokens, where, existing, rubric_key, chapter_name, main_key):
        seen = {a for a, _ in existing}
        out = []
        for token, grade in tokens:
            canon = by_norm.get(alias_norm(token))
            if canon is None:
                unresolved[token] += 1
                unresolved_context[(token, chapter_name, main_key, rubric_key)] += 1
            elif canon in seen:
                issues["duplicate_remedy_in_rubric"].append(f"{where}: {canon}")
            else:
                seen.add(canon)
                out.append((canon, grade))
        return out

    for path in content_files(raw_dir):
        first_page = int(path.stem[4:])
        own_pages = range(max(first_page, 1), first_page + 5)
        page_owned = False
        started = False
        for line in page_lines(path):
            text = line.text
            if text.startswith("----------"):
                started = True
                if in_header:                 # header closes: read chapter / page from it
                    for h in header_lines:
                        m = HEADER_RE.match(h)
                        if m:
                            new_chapter, page = m.group("chapter").strip(), m.group("page")
                            page_owned = int(page) in own_pages
                            if page_owned and new_chapter != chapter:
                                chapter = new_chapter
                                if chapter not in roots:
                                    roots[chapter] = Rubric(
                                        f"KENT|{chapter}", None, chapter, chapter, chapter, chapter,
                                        0, len(rubrics) + 1, "", page, [], [chapter], -1)
                                    rubrics.append(roots[chapter])
                                    keys.add(roots[chapter].key)
                                stack = [roots[chapter]]
                    header_lines = []
                in_header = not in_header
                continue
            if in_header:
                header_lines.append(text)
                continue
            if not started or line.depth < BASE_DEPTH or text.startswith(("Copyright", "®")):
                continue
            if chapter is None or not page_owned:
                continue                       # page belongs to the neighbouring file

            name, remedies = split_remedies(line)
            if name == chapter:                # chapter title line, e.g. "HEARING" — or the
                root = stack[0]                # chapter-wide rubric "VERTIGO : Acon., …"
                root.remedies.extend(resolve(remedies, root.path, root.remedies, root.key, chapter, chapter))
                continue

            html_depth = line.depth - BASE_DEPTH
            m = MAIN_RE.match(name)
            is_main = bool(m) and len(m.group(1).replace(" ", "")) >= 2
            if is_main and html_depth > 0:
                issues["forced_main"].append(f"{chapter} p.{page}: '{name[:70]}' (HTML depth {html_depth})")
                html_depth = 0
            if not is_main and html_depth == 0 and len(stack) > 1:
                # a lower-case line at main level: the HTML closed one </dir> too many
                issues["lowercase_at_main_level"].append(f"{chapter} p.{page}: '{name[:70]}'")
                html_depth = stack[-1].html_depth + 1
            # parent = nearest open rubric written less deeply; this absorbs skipped levels
            while len(stack) > 1 and stack[-1].html_depth >= html_depth:
                stack.pop()
            parent = stack[-1]                 # never empty: the chapter root stays at the bottom
            # location after a location's own (lower-case) modalities: sibling, not child
            if (parent and CAPITALISED_RE.match(name) and is_location(parent.name)
                    and last_child.get(parent.key) and not CAPITALISED_RE.match(last_child[parent.key])):
                issues["location_unnested"].append(
                    f"{chapter} p.{page}: '{name[:50]}' moved out of '{parent.name[:40]}'")
                stack.pop()
                parent = stack[-1]
                html_depth = parent.html_depth + 1
            depth = parent.depth + 1
            if html_depth > depth:
                issues["skipped_level"].append(
                    f"{chapter} p.{page}: '{name[:60]}' written at depth {html_depth}, filed at {depth}")

            refs = []
            while True:                        # "(See A) (See B)" — strip every trailing reference
                sm = SEE_RE.search(name)
                if not sm:
                    break
                refs.insert(0, sm.group(1))
                name = name[: sm.start()].strip()
            see_also = "; ".join(refs)
            if not name:
                issues["empty_name"].append(f"{chapter} p.{page}: {text[:70]}")
                continue

            main_key = m.group(1) if (is_main and depth == 1) else parent.main_key
            path_parts = parent.parts + [name]
            full_path = " > ".join(path_parts)
            key = "KENT|" + ">".join(path_parts)
            if key in keys:
                n = 2
                while f"{key}#{n}" in keys:
                    n += 1
                issues["duplicate_path"].append(f"{full_path} (stored as #{n})")
                key = f"{key}#{n}"
            keys.add(key)

            pending_main = m.group(1) if (is_main and depth == 1) else parent.main_key
            resolved = resolve(remedies, full_path, [], key, chapter, pending_main)

            rub = Rubric(key, parent.key, chapter, main_key, name, full_path,
                         depth, len(rubrics) + 1, see_also, page, resolved, path_parts, html_depth)
            rubrics.append(rub)
            stack.append(rub)
            last_child[parent.key] = name

    return ParseResult(rubrics, remedy_list, issues, unresolved, unresolved_context)


# ----------------------------------------------------------------------------- output

def write_outputs(res: ParseResult, out_dir: Path = OUT_DIR) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "remedies.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["canonical_abbrev", "full_name", "alias_norm"])
        for abbrev, name in res.remedies:
            w.writerow([abbrev, name, alias_norm(abbrev)])
    with (out_dir / "rubrics.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["rubric_key", "parent_key", "chapter", "main_key", "name", "path", "depth",
                    "sort_order", "see_also", "source_page"])
        for r in res.rubrics:
            w.writerow([r.key, r.parent_key or "", r.chapter, r.main_key, r.name, r.path, r.depth,
                        r.sort_order, r.see_also, r.source_page])
    with (out_dir / "rubric_remedies.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["rubric_key", "remedy_abbrev", "grade"])
        for r in res.rubrics:
            for abbrev, grade in r.remedies:
                w.writerow([r.key, abbrev, grade])
    with (out_dir / "unresolved_remedies.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["source_code", "alias", "occurrences", "chapter", "main_key", "rubric_key",
                    "suggested_canonical_abbrev", "reason", "canonical_abbrev", "full_name",
                    "decided_by", "note"])
        merged: Counter = Counter()
        for (token, chapter, main_key, rubric_key), n in res.unresolved_context.items():
            merged[(alias_norm(token), chapter, main_key, rubric_key)] += n
        for (norm, chapter, main_key, rubric_key), n in merged.most_common():
            sugg, why = KENT_SUGGESTIONS.get(norm, ("", ""))
            printed = next(t for t in res.unresolved if alias_norm(t) == norm)
            w.writerow(["KENT", printed, n, chapter, main_key, rubric_key, sugg, why, "", "", "", ""])
    (out_dir / "report.md").write_text(render_report(res), encoding="utf-8")


def render_report(res: ParseResult) -> str:
    links = sum(len(r.remedies) for r in res.rubrics)
    grades = Counter(g for r in res.rubrics for _, g in r.remedies)
    per_ch = Counter(r.chapter for r in res.rubrics)
    out = ["# Kent's Repertory — parse report", "",
           f"- Remedies in Kent's list: **{len(res.remedies)}**",
           f"- Rubrics: **{len(res.rubrics)}** in {len(per_ch)} chapters",
           f"- Rubric–remedy links: **{links}** (grade 3: {grades[3]}, grade 2: {grades[2]}, grade 1: {grades[1]})",
           f"- Unresolved remedy tokens: **{sum(res.unresolved.values())}** ({len(res.unresolved)} distinct)",
           "", "## Rubrics per chapter", "", "| Chapter | Rubrics |", "|---|---|"]
    out += [f"| {c} | {n} |" for c, n in per_ch.items()]
    for kind, items in sorted(res.issues.items()):
        out += ["", f"## {kind} ({len(items)})", ""] + [f"- {i}" for i in items[:200]]
        if len(items) > 200:
            out.append(f"- … {len(items) - 200} more")
    if res.unresolved:
        out += ["", "## Unresolved remedy tokens", "", "| Token | Count |", "|---|---|"]
        out += [f"| `{t}` | {n} |" for t, n in res.unresolved.most_common()]
    return "\n".join(out) + "\n"


def main() -> int:
    res = parse()
    write_outputs(res)
    print(render_report(res).split("## Rubrics per chapter")[0])
    print(f"Written to {OUT_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
