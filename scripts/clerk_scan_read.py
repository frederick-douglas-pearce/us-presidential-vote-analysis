"""Render, tile and batch a scanned Clerk edition for blind readers (#819, D150 (1)).

D150 (1) sets how a scanned edition of the House Clerk's *Statistics* gets its second
readings: render, rotate and deskew the pages; give blind reader subagents a state and
its page images, never a transcribed figure; match what they read to the national table
(``python -m usvote.clerk match``, #796, D151). This script is the imaging and batching
half. The procedure around it, with the judgment steps no script can carry, is
``.claude/skills/clerk-scan-reading/SKILL.md``; the two reader prompts are templates
beside it.

Subcommands::

    render --year Y --pdf PATH --pages SPEC --out DIR [--rotate {0,90,180,270}]
           [--max-skew DEGREES]
    tile   --image p-NN.png --label X0:X1 --header Y0:Y1 --body Y0:Y1 --figures X0:X1
           --out DIR [--max-side PX] [--max-tokens N]
    batch  --year Y --map FILE --pages-dir DIR (--table-pages SPEC | --edition-tsv FILE)
           --out DIR [--per-batch N]
    pad    --readers DIR [--readers DIR ...] --out DIR
    reread --year Y --cells FILE --images p-NN-t-KK.png [...] --out DIR

Exit status: 0 OK; 1 refused (a guard fired, or a page could not be set upright); 2 an
input or usage error, a file that cannot be read, or ``pdftoppm`` failing.

**The corpus (D138 (e), D151 (3)).** ``render`` reads a PDF only from ``--pdf``, and
only after its sha256 matches the Clerk edition catalog's pin for ``--year``
(:mod:`usvote.clerk.sources`, this script's one import from the package). It never names
the corpus directory's environment variable and reads no environment variable itself
(only the lookup of ``pdftoppm`` on ``PATH`` consults the environment), and it runs in
no CI job.

**Nothing is written into a git checkout.** Every output directory, and every file
written, is resolved and refused if it lies in this repository or under any directory
holding a ``.git`` entry (another checkout, an agent's worktree); ``pdftoppm`` writes
into a temporary directory under ``render``'s ``--out``. So no page image, tile,
manifest or reader file written through this script can land in the repo. (Readers write
their own files, into the ``readers`` directory ``batch`` creates; the alias file is the
orchestrator's to keep outside the repo.)

**Blindness.** ``batch`` and ``reread`` read nothing of a transcription but
``edition.tsv``'s ``table_pages`` (``--edition-tsv``): they take no edition directory
and no table, import nothing that reads one, and fill the prompt templates only through
placeholders whose values the script checks: state names and headings carry no digit,
pages are within the edition and tile numbers two digits, and no value carries a
control character. A template that carries a digit is refused. Each batch gets copies
of only its own states' page images, and the national-table pages are refused in a
section reader's batch.
**What remains is closed only by instruction** (SKILL.md): an orchestrator who has seen
the table must not add text to a reader's prompt (a reader is spawned with its
``spawn.txt`` line and nothing else), nor spell a figure in words in a state name or
heading, nor put one in an ``--out`` path; and a reader can still open a path it
guesses, which its prompt and its agent's instructions forbid.

**Reader files.** ``pad`` copies the readers' files, with only their missing trailing
blank fields restored (a reader's file can lose each line's trailing tabs), into one
directory ``match`` reads in D151 (2)'s six-field form. Given several reader directories
in order, a state read again in a later one replaces its rows from the earlier ones, so
a re-read never writes over a reader's file. A re-read that reads a state differently in
any way (a different figure, even where the first read doubted it, or an added or
dropped line) is reported for the owner; one that gives the same figures reads the same,
whatever either read doubted.

**Upright and deskew (D150 (1), (3)).** ``render`` refuses a blank page outright. It
finds a page's quarter turn by comparing the line-scale periodicity of its row and
column ink profiles (text lines give the row profile a strong period between about a
twelfth and two fifths of an inch). It tells upright from upside down by the text-line
ascender step (in an upright word the sparse band of ascenders and capitals sits above
the dense x-height band), and cross-checks it with the figures' comma tails (a comma
hangs below the baseline), which may only refuse. Lining digits carry no ascender step,
so a page of figures alone gives no answer; a page whose cues are weak or disagree is
refused unless ``--rotate`` gives the counter-clockwise turn, which nothing then checks.
The skew is the angle within ``--max-skew`` (default 1.5 degrees, #766's range, at most
5) that maximizes the row profile's squared gradient, found at 0.05 degrees and refined
at 0.01, ties going to level. A page whose skew may lie beyond the range is refused: a
wider, coarser search finds its best outside it, or the best angle lies on its edge.
``render`` adds pages to an existing render output of the same edition, so a refused
page is rendered again into the same directory and ``render.json``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np
from numpy.typing import NDArray
from PIL import Image

from usvote.clerk.sources import EDITIONS_BY_YEAR

#: The repository this script lives in.
REPO_ROOT = Path(__file__).resolve().parents[1]
#: The skill that drives this script, and the reader prompt templates it holds.
SKILL_DIR = REPO_ROOT / ".claude" / "skills" / "clerk-scan-reading"
SECTION_TEMPLATE = SKILL_DIR / "section-reader.md"
TABLE_TEMPLATE = SKILL_DIR / "table-reader.md"

#: D150 (1): pages are rendered at 300 dpi.
DPI = 300
#: D150 (1), (3): the skew search range, in degrees either side of level, as #766
#: searched it. ``--max-skew`` widens it for a page refused for its skew, up to
#: MAX_SKEW_LIMIT (1980's state sections pp. 13-25 include pages near two degrees).
SKEW_LIMIT = 1.5
MAX_SKEW_LIMIT = 5.0
COARSE_STEP = 0.05
FINE_STEP = 0.01
#: The least margin between the two quarter-turn classes (ratio of line-scale power),
#: and the least ascender-step score, for ``render`` to set a page upright unaided.
MIN_TURN_RATIO = 1.5
MIN_UPRIGHT_SCORE = 0.3
#: The least evidence (pixel columns of words carrying an ascender step, about six and
#: two thirds inches of words at 300 dpi) the upright test needs before it answers. Of
#: the 105 pages of 1976 and 1980 the first version set upright, only 1980 p. 52 (set
#: upside down, 1,198) and p. 68 (1,295) fall below it.
MIN_UPRIGHT_WEIGHT = 2000
#: The figures' comma tails are a second, independent upright cue (a comma hangs below
#: the baseline). With at least this much evidence, a tail score that contradicts the
#: ascender cue by more than MAX_TAIL_CONTRADICTION refuses the page (1980 p. 52, an
#: upside-down recapitulation whose ascender score read +0.39, tail -0.94).
MIN_TAIL_WEIGHT = 1000
#: A page with less mean ink than this, or no text line, is blank: refused as such
#: rather than sent through the turn and skew searches, which have nothing to measure.
MIN_PAGE_INK = 0.002
MAX_TAIL_CONTRADICTION = 0.5

#: A tile's target: at least this many dots per inch once the reader's image limits
#: have scaled it (#819: "about 200 dpi effective").
TARGET_DPI = 200
#: The image limits the readers' model scales an image down to, as #819's review read
#: Anthropic's vision documentation on 2026-12-22: the high-resolution tier's long edge
#: and its visual-token cap, one token per square patch of PATCH_PX pixels. Override
#: with --max-side and --max-tokens if they change.
MAX_SIDE = 2576
MAX_TOKENS = 4784
PATCH_PX = 28
#: The white rule between a tile's label strip and its band, and its header and body.
TILE_GAP = 10
#: A band is cut only at a column that is blank over the header and body rows: one
#: whose dark pixels form no vertical run taller than MAX_DOT_RUN (a leader dot, a speck
#: of scanner noise, a horizontal rule; a stroke of a figure or a letter is taller),
#: inside a blank run at least as wide as the page's digits are tall, and never under
#: MIN_BLANK_RUN pixels (a gutter, not the gap inside or between digits, nor the lane
#: the thousands commas of right-aligned figures leave, which is narrower than a
#: digit is tall). 1976's national table prints dot leaders through its empty cells,
#: so no gutter of it is free of ink.
MAX_DOT_RUN = 9
MIN_BLANK_RUN = 12

#: D150 (10): a reader is given about nine states.
PER_BATCH = 9
MAX_PER_BATCH = 15
#: A page's top and bottom halves overlap by this fraction of the page's height.
HALF_OVERLAP = 0.1

#: D151 (2), the reader-file header ``match`` reads. A copy, not an import (this script
#: imports nothing that reads a transcription); a test pins it to
#: ``match.READER_HEADER``.
READER_HEADER = ("state", "printing", "page", "label", "figure", "unclear")
#: The table re-reader's answer file.
ANSWER_HEADER = ("state", "heading", "figure", "unclear")

_PLACEHOLDER = re.compile(r"\{\{([a-z_]+)\}\}")
_PAGE_SPEC_PART = re.compile(r"([0-9]+)(?:-([0-9]+))?")
_SPAN = re.compile(r"([0-9]+):([0-9]+)")
#: A rendered page image, and a tile cut from one: the PDF page, then the tile number.
_PAGE_IMAGE = re.compile(r"p-([0-9]+)\.png")
_TILE_IMAGE = re.compile(r"p-([0-9]+)-t-([0-9]+)\.png")
#: A state name in a batch map: letters, spaces and full stops.
_STATE_CHARS = frozenset(" .")
#: A column heading in a re-read cell file: letters and these.
_HEADING_CHARS = frozenset(" .-'&/()")


class Refused(Exception):
    """A guard refused the run (exit 1)."""


class InputError(Exception):
    """An input or usage error (exit 2)."""


# --- the checkout guard ---------------------------------------------------------------


def checkout_holding(path: Path) -> Path | None:
    """The git checkout ``path`` lies in, or None.

    ``path`` is resolved first (symlinks followed, missing parts kept), so a relative
    path, a symlinked directory or a symlinked file is judged by where it really points.
    It lies in a checkout if it is this repository or under it, or if it or any ancestor
    holds a ``.git`` entry (a directory, or the file a worktree has).
    """
    resolved = path.resolve()
    if resolved == REPO_ROOT or REPO_ROOT in resolved.parents:
        return REPO_ROOT
    for ancestor in (resolved, *resolved.parents):
        if (ancestor / ".git").exists() or (ancestor / ".git").is_symlink():
            return ancestor
    return None


def refuse_inside_checkout(path: Path, what: str) -> None:
    """Raise :class:`Refused` if ``path`` lies in a git checkout."""
    holder = checkout_holding(path)
    if holder is not None:
        raise Refused(
            f"{what} {path} lies in the git checkout at {holder}; write page images, "
            "tiles, manifests and reader output outside any checkout"
        )


def control_characters(text: str) -> list[str]:
    """The Unicode category C characters (controls, line breaks, tabs) in ``text``."""
    return sorted({repr(ch) for ch in text if unicodedata.category(ch).startswith("C")})


def _check_path_text(path: Path, what: str) -> None:
    """Refuse a path whose text carries a control character: paths reach prompts.
    Both the path as given and the path it resolves to are checked."""
    bad = control_characters(str(path) + str(path.resolve()))
    if bad:
        raise InputError(f"{what} {path!r} holds control characters {bad}")


def _out_dir(path: Path, what: str) -> Path:
    """Check an output directory and create it, empty."""
    refuse_inside_checkout(path, what)
    _check_path_text(path, what)
    if path.exists() and (not path.is_dir() or any(path.iterdir())):
        raise InputError(f"{what} {path} exists and is not an empty directory")
    path.mkdir(parents=True, exist_ok=True)
    return path


def _write_text(path: Path, text: str) -> None:
    refuse_inside_checkout(path, "output file")
    path.write_text(text, encoding="utf-8")


def _save_png(image: Image.Image, path: Path) -> None:
    refuse_inside_checkout(path, "output file")
    image.save(path, format="PNG")


def _copy(src: Path, dst: Path) -> None:
    refuse_inside_checkout(dst, "output file")
    shutil.copyfile(src, dst)


# --- small parsers --------------------------------------------------------------------


def edition_for(year: int) -> Any:
    """The catalog's edition for ``year``, or :class:`InputError`."""
    try:
        return EDITIONS_BY_YEAR[year]
    except KeyError:
        raise InputError(f"no Clerk edition for {year} in the catalog") from None


def parse_pages(spec: str, last_page: int) -> list[int]:
    """Pages from ``N``, ``N-M`` and comma lists, each within ``1..last_page``."""
    pages: list[int] = []
    for part in spec.split(","):
        m = _PAGE_SPEC_PART.fullmatch(part.strip())
        if not m:
            raise InputError(f"page spec {spec!r}: {part!r} is not N or N-M")
        first = int(m.group(1))
        last = int(m.group(2)) if m.group(2) else first
        if not 1 <= first <= last <= last_page:
            raise InputError(
                f"page spec {spec!r}: {part!r} is outside the edition's pages "
                f"1-{last_page}"
            )
        pages.extend(range(first, last + 1))
    if len(set(pages)) != len(pages):
        raise InputError(f"page spec {spec!r} names a page twice")
    return pages


def parse_span(text: str, what: str) -> tuple[int, int]:
    """``A:B`` with ``A < B``."""
    m = _SPAN.fullmatch(text)
    if not m or int(m.group(1)) >= int(m.group(2)):
        raise InputError(f"{what} {text!r} is not A:B with A < B")
    return int(m.group(1)), int(m.group(2))


def page_image_name(year: int, page: int, suffix: str = "") -> str:
    """``p-NN.png``: the PDF page, zero-padded to the edition's page-count width."""
    width = max(2, len(str(edition_for(year).pages)))
    return f"p-{page:0{width}d}{suffix}.png"


def has_digit(text: str) -> bool:
    """True if ``text`` holds any decimal digit, in any script (fullwidth included)."""
    return any(unicodedata.category(ch) == "Nd" for ch in text)


def _name_ok(text: str, extra: frozenset[str]) -> bool:
    return (
        bool(text.strip())
        and text == text.strip()
        and all(unicodedata.category(ch).startswith("L") or ch in extra for ch in text)
    )


def read_state_map(path: Path) -> list[tuple[str, list[int]]]:
    """The transcriber's state-to-pages map: ``<state>\\t<page>[,<page>...]`` per line.

    Exactly two fields; the state letters, spaces and full stops only; pages ASCII
    whole numbers. Nothing else is accepted, so the map carries no digit but its page
    numbers. (A figure spelled out in words would pass: SKILL.md forbids writing one.)
    """
    rows: list[tuple[str, list[int]]] = []
    seen: set[str] = set()
    problems: list[str] = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        fields = line.split("\t")
        if len(fields) != 2:
            problems.append(
                f"line {n}: {len(fields)} fields, not a state and its pages"
            )
            continue
        state, pages = fields
        if not _name_ok(state, _STATE_CHARS):
            problems.append(
                f"line {n}: state {state!r} is not letters, spaces and stops"
            )
            continue
        if not re.fullmatch(r"[0-9]+(,[0-9]+)*", pages):
            problems.append(
                f"line {n}: pages {pages!r} are not whole numbers joined by ','"
            )
            continue
        if state in seen:
            problems.append(f"line {n}: {state} appears twice")
            continue
        seen.add(state)
        rows.append((state, [int(p) for p in pages.split(",")]))
    if not rows and not problems:
        problems.append("the map is empty")
    if problems:
        raise InputError(f"state map {path}: " + "; ".join(problems))
    return rows


def read_table_pages_from_edition_tsv(path: Path, year: int) -> list[int]:
    """``table_pages`` from an ``edition.tsv``, and nothing else from it.

    The file must be named ``edition.tsv``, start with the ``key value`` header, give
    ``year`` as ``year``, and name neither key twice; ``table_pages`` must be ``N`` or
    ``N-M`` within the edition's pages. Only ``table_pages`` is returned; no other value
    of the file (``denominator_none`` quotes figures) is read into anything this script
    writes.
    """
    if path.name != "edition.tsv":
        raise InputError(f"{path} is not an edition.tsv")
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0] != "key\tvalue":
        raise InputError(
            f"{path}: the first line is not the 'key<TAB>value' header (check for a "
            "BOM or CRLF line ends)"
        )
    values: dict[str, str] = {}
    for line in lines[1:]:
        key, _, value = line.partition("\t")
        if key in ("year", "table_pages"):
            if key in values:
                raise InputError(f"{path}: {key} is given twice")
            values[key] = value
    if values.get("year") != str(year):
        raise InputError(f"{path}: year {values.get('year')!r} is not --year {year}")
    spec = values.get("table_pages", "")
    if "," in spec:
        raise InputError(f"{path}: table_pages {spec!r} is not N or N-M")
    try:
        return parse_pages(spec, edition_for(year).pages)
    except InputError as exc:
        raise InputError(f"{path}: table_pages: {exc}") from None


# --- templates ------------------------------------------------------------------------


def template_problems(text: str) -> list[str]:
    """Why ``text`` may not be a reader prompt template: a digit anywhere."""
    found = sorted({ch for ch in text if unicodedata.category(ch) == "Nd"})
    return [f"the template holds digits {found}"] if found else []


#: The placeholders whose values may hold a line break (lists the script builds, one
#: checked item to a line) and a tab (the reader-file header).
_MULTILINE_VALUES = frozenset({"states", "images"})
_TABBED_VALUES = frozenset({"header"})


def fill_template(template: str, values: dict[str, str]) -> str:
    """Fill ``{{name}}`` placeholders; every placeholder filled, every value used.

    The one chokepoint for what reaches a reader's prompt: a template holding a digit
    is refused, and so is a value holding a control character, except the line breaks
    of a list and the tabs of the header.
    """
    problems = template_problems(template)
    if problems:
        raise Refused("reader prompt template refused: " + "; ".join(problems))
    for name, value in values.items():
        allowed = ("\n" if name in _MULTILINE_VALUES else "") + (
            "\t" if name in _TABBED_VALUES else ""
        )
        bad = control_characters("".join(ch for ch in value if ch not in allowed))
        if bad:
            raise Refused(f"the value of {{{{{name}}}}} holds control characters {bad}")
    names = set(_PLACEHOLDER.findall(template))
    if names != set(values):
        raise InputError(
            f"template placeholders {sorted(names)} do not match the values "
            f"{sorted(values)}"
        )
    return _PLACEHOLDER.sub(lambda m: values[m.group(1)], template)


def _read_template(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise InputError(f"cannot read the template {path}: {exc}") from None


# --- imaging --------------------------------------------------------------------------


Ink = NDArray[np.float32]


def ink(image: Image.Image) -> Ink:
    """Ink per pixel, 0 (white) to 1 (black)."""
    gray = np.asarray(image.convert("L"), dtype=np.float32)
    return np.asarray(1.0 - gray / 255.0, dtype=np.float32)


def gradient_score(a: Ink) -> float:
    """The row profile's mean squared gradient: largest when text lines are level."""
    profile = a.mean(axis=1)
    return float(np.mean(np.diff(profile) ** 2))


def line_power(profile: NDArray[Any], dpi: float) -> float:
    """The share of a profile's power at text-line periods (1/12 to 2/5 of an inch)."""
    p = profile - profile.mean()
    power = np.abs(np.fft.rfft(p)) ** 2
    n = len(p)
    if n < 4 or power[1:].sum() <= 0:
        return 0.0
    k = np.arange(1, len(power))
    period = n / k
    band = (period >= dpi / 12) & (period <= dpi * 0.4)
    return float(power[1:][band].sum() / power[1:].sum())


def rotate(image: Image.Image, degrees: float) -> Image.Image:
    """Rotate counter-clockwise by ``degrees``, white fill, same size."""
    return image.rotate(degrees, resample=Image.Resampling.BICUBIC, fillcolor=255)


def _angles(lo: float, hi: float, step: float) -> list[float]:
    n = round((hi - lo) / step)
    return [round(lo + i * step, 4) for i in range(n + 1)]


def _best_angle(image: Image.Image, angles: Iterable[float]) -> float:
    """The angle whose rotation scores best; a tie goes to the angle nearest level."""
    best_angle, best_score = 0.0, -1.0
    for angle in angles:
        turned = image.rotate(angle, resample=Image.Resampling.BILINEAR, fillcolor=255)
        score = gradient_score(ink(turned))
        if score > best_score or (score == best_score and abs(angle) < abs(best_angle)):
            best_angle, best_score = angle, score
    return best_angle


def measure_skew(image: Image.Image, limit: float = SKEW_LIMIT) -> float:
    """The rotation (degrees, counter-clockwise) that levels ``image``'s text lines.

    Searched within ``limit`` (default :data:`SKEW_LIMIT`) at :data:`COARSE_STEP` on a
    half-size copy, then at :data:`FINE_STEP` around the best at full size. Refused when
    the page may be skewed beyond the range: a wider, coarser search (twice the range,
    0.1 degree steps on a quarter-size copy) finds its best outside it, or the best
    coarse angle lies on the range's edge. (A skew beyond the range can leave a lesser
    peak inside it, which the edge test alone would take.)
    """
    wide = _best_angle(image.reduce(4), _angles(-2 * limit, 2 * limit, 0.1))
    if abs(wide) > limit:
        raise Refused(
            f"the page reads as skewed {wide:+.1f} degrees, beyond the search range "
            f"(+/-{limit}); check the page by eye and give a wider --max-skew"
        )
    half = image.reduce(2)
    coarse = _best_angle(half, _angles(-limit, limit, COARSE_STEP))
    if abs(coarse) >= limit - 1e-9:
        raise Refused(
            f"the best skew correction is at the search's edge ({coarse:+.2f} "
            "degrees); check the page by eye and give a wider --max-skew"
        )
    return _best_angle(
        image, _angles(coarse - COARSE_STEP, coarse + COARSE_STEP, FINE_STEP)
    )


def turn_class(image: Image.Image, limit: float = SKEW_LIMIT) -> tuple[int, float]:
    """Whether text lines run across (0) or down (1) the page, and the margin.

    Each orientation is levelled coarsely first (a skew smears the row profile), then
    the share of line-scale power in its row profile is compared. The margin is the
    larger share over the smaller.
    """
    small = image.reduce(4)
    dpi = DPI / 4
    powers = []
    for quarter in (0, 1):
        turned = small.rotate(90 * quarter, expand=True)
        angle = _best_angle(turned, _angles(-limit, limit, 0.1))
        level = turned.rotate(angle, resample=Image.Resampling.BILINEAR, fillcolor=255)
        powers.append(line_power(ink(level).mean(axis=1), dpi))
    hi, lo = max(powers), min(powers)
    return (0 if powers[0] >= powers[1] else 1), (hi / lo if lo > 0 else float("inf"))


def _runs(mask: NDArray[np.bool_]) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    start = None
    for i, on in enumerate(mask.tolist()):
        if on and start is None:
            start = i
        elif not on and start is not None:
            out.append((start, i))
            start = None
    if start is not None:
        out.append((start, len(mask)))
    return out


def text_lines(a: Ink) -> list[tuple[int, int]]:
    """The row spans of a levelled page's text lines (thin rules dropped)."""
    profile = a.mean(axis=1)
    if profile.max() <= 0:
        return []
    floor = max(float(profile.max()) * 0.04, 1e-3)
    spans = _runs(profile > floor)
    if not spans:
        return []
    median = float(np.median([e - s for s, e in spans]))
    return [(s, e) for s, e in spans if e - s >= 0.5 * median]


def _is_step(zone: NDArray[Any], height: int, core_mean: float) -> bool:
    """A sparse band at a word group's end.

    It is 20 to 45 percent of the group's height, under a third of its core's density.
    """
    return 0.2 * height <= len(zone) <= 0.45 * height and (
        float(zone.mean()) < core_mean / 3
    )


class UprightCues(NamedTuple):
    """Two independent upright cues of a levelled page, each with its evidence.

    ``score`` is the ascender cue and ``tail`` the comma-tail cue; each is +1 for
    upright and -1 for upside down, and each weight is the width of the word groups
    behind it, in pixels.
    """

    score: float
    weight: float
    tail: float
    tail_weight: float


def _is_tail(zone: NDArray[Any], height: int, core_mean: float) -> bool:
    """A comma tail: a sparse band of 5 to 19 percent of a group's height."""
    return 0.05 * height <= len(zone) <= 0.19 * height and (
        float(zone.mean()) < core_mean / 3
    )


def _signed(plus: float, minus: float) -> float:
    total = plus + minus
    return (plus - minus) / total if total else 0.0


def upright_cues(a: Ink) -> UprightCues:
    """The ascender and comma-tail cues of a levelled page.

    Each text line is cut into word groups at gaps of more than a third of its height.
    In a group, the core is the rows at half its peak ink or more; a sparse band at one
    end (20 to 45 percent of its height, under a third of the core's density) is a step.
    Upright Latin words carry it above (ascenders and capitals over the x-height band);
    upside down, below. Figures carry none. The score is (above - below) / (above +
    below), weighted by group width; the evidence is that total width.

    The tail cue reads the groups with no band above their core (lining figures): a
    comma tail (5 to 19 percent of the height) below the core is upright, above it
    upside down.
    """
    above = below = tail_down = tail_up = 0.0
    for top, bottom in text_lines(a):
        strip = a[top:bottom]
        height = bottom - top
        cols = strip.sum(axis=0)
        groups: list[tuple[int, int]] = []
        for x0, x1 in _runs(cols > 0.02 * height):
            if groups and x0 - groups[-1][1] < height / 3:
                groups[-1] = (groups[-1][0], x1)
            else:
                groups.append((x0, x1))
        for x0, x1 in groups:
            if x1 - x0 < height:
                continue
            p = strip[:, x0:x1].mean(axis=1)
            nz = np.flatnonzero(p > 0.02 * p.max())
            p = p[nz[0] : nz[-1] + 1]
            n = len(p)
            core = np.flatnonzero(p >= 0.5 * p.max())
            core_mean = float(p[core[0] : core[-1] + 1].mean())

            top_zone, bottom_zone = p[: core[0]], p[core[-1] + 1 :]
            up = _is_step(top_zone, n, core_mean)
            down = _is_step(bottom_zone, n, core_mean)
            if up and not down:
                above += x1 - x0
            elif down and not up:
                below += x1 - x0
            if _is_tail(bottom_zone, n, core_mean) and len(top_zone) < 0.05 * n:
                tail_down += x1 - x0
            elif _is_tail(top_zone, n, core_mean) and len(bottom_zone) < 0.05 * n:
                tail_up += x1 - x0
    return UprightCues(
        _signed(above, below),
        above + below,
        _signed(tail_down, tail_up),
        tail_down + tail_up,
    )


@dataclass(frozen=True)
class Upright:
    """How a page was set upright: quarter turns applied (counter-clockwise), skew."""

    quarter_turns: int
    skew: float
    turn_margin: float | None
    upright_score: float | None
    tail_score: float | None
    given: bool


def set_upright(
    image: Image.Image, given_turns: int | None, max_skew: float = SKEW_LIMIT
) -> tuple[Image.Image, Upright]:
    """Turn ``image`` upright and level it; refuse when unsure and not given the turn.

    ``skew`` is the counter-clockwise rotation applied after the quarter turns. The
    ascender cue decides upright from upside down; the comma-tail cue may only refuse,
    where it has the evidence and contradicts it.
    """
    page_ink = ink(image.reduce(2))
    if float(page_ink.mean()) < MIN_PAGE_INK or not text_lines(page_ink):
        raise Refused("a blank page: leave it out of --pages")
    if given_turns is not None:
        turned = image.rotate(90 * given_turns, expand=True)
        skew = measure_skew(turned, max_skew)
        return rotate(turned, skew), Upright(given_turns, skew, None, None, None, True)
    quarter, margin = turn_class(image, max_skew)
    if margin < MIN_TURN_RATIO:
        raise Refused(
            f"cannot tell whether the text runs across or down the page (margin "
            f"{margin:.2f} < {MIN_TURN_RATIO}); give --rotate"
        )
    turned = image.rotate(90 * quarter, expand=True)
    skew = measure_skew(turned, max_skew)
    level = rotate(turned, skew)
    cues = upright_cues(ink(level))
    score = cues.score
    if cues.weight < MIN_UPRIGHT_WEIGHT or abs(score) < MIN_UPRIGHT_SCORE:
        raise Refused(
            f"cannot tell upright from upside down (score {score:+.2f}, evidence "
            f"{cues.weight:.0f}); give --rotate"
        )
    direction = 1.0 if score > 0 else -1.0
    if (
        cues.tail_weight >= MIN_TAIL_WEIGHT
        and cues.tail * direction < -MAX_TAIL_CONTRADICTION
    ):
        raise Refused(
            f"the upright cues disagree (letters {score:+.2f}, figures' comma tails "
            f"{cues.tail:+.2f}); give --rotate"
        )
    how = Upright(quarter, skew, margin, score, cues.tail, False)
    if score > 0:
        return level, how
    return level.rotate(180), replace(how, quarter_turns=(quarter + 2) % 4)


#: Render one PDF page: (pdf, page, dpi, a scratch directory under ``--out``).
Rasterizer = Callable[[Path, int, int, Path], Image.Image]

#: The prefix of ``pdftoppm``'s scratch directories inside ``render``'s ``--out``.
_SCRATCH_PREFIX = ".pdftoppm-"


def pdftoppm(pdf: Path, page: int, dpi: int, workdir: Path) -> Image.Image:
    """Render one PDF page to grayscale with poppler's ``pdftoppm``.

    The PDF is passed as an absolute path, so no file name is read as an option, and
    the page is written into a scratch directory under ``workdir`` (``render``'s
    checked ``--out``), never the system temporary directory.
    """
    if shutil.which("pdftoppm") is None:
        raise InputError("pdftoppm (poppler-utils) is not installed")
    refuse_inside_checkout(workdir, "pdftoppm's scratch directory")
    with tempfile.TemporaryDirectory(dir=workdir, prefix=_SCRATCH_PREFIX) as tmp:
        prefix = Path(tmp) / "page"
        result = subprocess.run(
            [
                "pdftoppm",
                "-r",
                str(dpi),
                "-gray",
                "-f",
                str(page),
                "-l",
                str(page),
                "-singlefile",
                str(pdf.resolve()),
                str(prefix),
            ],
            capture_output=True,
            check=False,
        )
        if result.returncode != 0:
            raise InputError(
                f"pdftoppm failed on p. {page} (exit {result.returncode}): "
                + result.stderr.decode("utf-8", "replace").strip()
            )
        with Image.open(prefix.with_suffix(".pgm")) as im:
            return im.convert("L").copy()


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


RENDER_RECORD = "render.json"
RENDER_CONVENTION = (
    "quarter_turns: 90-degree counter-clockwise turns applied to set the page upright; "
    "skew_degrees: the counter-clockwise rotation then applied to level it (a page "
    "printed tilted clockwise by x degrees reads +x)"
)


def _render_out(out: Path, year: int, sha256: str) -> dict[str, Any]:
    """Open ``render``'s ``--out``: a new or empty directory, or an earlier render of
    the same edition holding nothing but render's own files. Return its record."""
    refuse_inside_checkout(out, "--out")
    _check_path_text(out, "--out")
    fresh: dict[str, Any] = {
        "year": year,
        "sha256": sha256,
        "dpi": DPI,
        "convention": RENDER_CONVENTION,
        "pages": [],
        "refused": [],
    }
    if not out.exists() or (out.is_dir() and not any(out.iterdir())):
        out.mkdir(parents=True, exist_ok=True)
        return fresh
    if not out.is_dir():
        raise InputError(f"--out {out} is not a directory")
    foreign = sorted(
        e.name
        for e in out.iterdir()
        if e.name != RENDER_RECORD
        and not _PAGE_IMAGE.fullmatch(e.name)
        and not e.name.startswith(_SCRATCH_PREFIX)
    )
    if foreign:
        raise InputError(
            f"--out {out} holds files render did not write: {foreign}; give a fresh "
            "--out"
        )
    try:
        record = json.loads((out / RENDER_RECORD).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise InputError(
            f"--out {out} has no readable {RENDER_RECORD}: {exc}"
        ) from None
    if record.get("year") != year or record.get("sha256") != sha256:
        raise InputError(
            f"--out {out} holds a render of year {record.get('year')!r} with sha256 "
            f"{record.get('sha256')!r}, not this edition; give a fresh --out"
        )
    if not isinstance(record.get("pages"), list) or not isinstance(
        record.get("refused"), list
    ):
        raise InputError(f"--out {out}: {RENDER_RECORD} is not render's record")
    return dict(record)


def cmd_render(
    year: int,
    pdf: Path,
    pages_spec: str,
    out: Path,
    rotate_degrees: int | None,
    rasterize: Rasterizer = pdftoppm,
    max_skew: float = SKEW_LIMIT,
) -> int:
    """Render, turn upright and deskew pages of a pinned edition.

    ``--out`` may be an earlier render of the same edition: the pages given are added
    to it and to its ``render.json``. A page it already holds is refused (one set wrong
    is a tool failure: stop for the owner, and render into a fresh ``--out``); a page
    it lists as refused is rendered again, and its record replaced.
    """
    refuse_inside_checkout(out, "--out")
    edition = edition_for(year)
    pages = parse_pages(pages_spec, edition.pages)
    if not 0 < max_skew <= MAX_SKEW_LIMIT:
        raise InputError(f"--max-skew {max_skew} is outside (0, {MAX_SKEW_LIMIT}]")
    if not pdf.is_file():
        raise InputError(f"--pdf {pdf} is not a file")
    actual = sha256_of(pdf)
    if actual != edition.sha256:
        raise Refused(
            f"--pdf {pdf} has sha256 {actual}, not the catalog's pin for {year} "
            f"({edition.sha256}); nothing rendered"
        )
    record = _render_out(out, year, actual)
    done = {p["page"] for p in record["pages"]}
    again = sorted(set(pages) & done)
    if again:
        raise Refused(
            f"--out {out} already holds p. {again} set upright; nothing rendered. If "
            "one is set wrong, stop for the owner and render into a fresh --out"
        )
    given = None if rotate_degrees is None else rotate_degrees // 90
    refused_now: list[dict[str, Any]] = []
    set_now: list[dict[str, Any]] = []
    for page in pages:
        image = rasterize(pdf, page, DPI, out)
        try:
            upright, how = set_upright(image, given, max_skew)
        except Refused as exc:
            refused_now.append(
                {"page": page, "reason": str(exc), "max_skew_degrees": max_skew}
            )
            continue
        name = page_image_name(year, page)
        _save_png(upright, out / name)
        set_now.append(
            {
                "page": page,
                "file": name,
                "quarter_turns": how.quarter_turns,
                "skew_degrees": how.skew,
                "max_skew_degrees": max_skew,
                "turn_margin": how.turn_margin,
                "upright_score": how.upright_score,
                "tail_score": how.tail_score,
                "rotate_given": how.given,
            }
        )
    touched = set(pages)
    record["refused"] = sorted(
        [r for r in record["refused"] if r.get("page") not in touched] + refused_now,
        key=lambda r: r["page"],
    )
    record["pages"] = sorted(record["pages"] + set_now, key=lambda p: p["page"])
    _write_text(out / RENDER_RECORD, json.dumps(record, indent=1) + "\n")
    for p in set_now:
        print(
            f"p. {p['page']}: {p['quarter_turns'] * 90} deg, "
            f"skew {p['skew_degrees']:+.2f}"
        )
    if refused_now:
        for r in refused_now:
            print(f"p. {r['page']}: refused: {r['reason']}", file=sys.stderr)
        return 1
    return 0


# --- tiles ----------------------------------------------------------------------------


def tile_scale(width: int, height: int, max_side: int, max_tokens: int) -> float:
    """The factor a reader's image limits scale a ``width`` x ``height`` image by."""
    by_side = max_side / max(width, height)
    by_area = float((max_tokens * PATCH_PX * PATCH_PX / (width * height)) ** 0.5)
    return min(1.0, by_side, by_area)


def _max_band(label_w: int, height: int, max_side: int, max_tokens: int) -> int:
    """The widest band whose tile still reads at :data:`TARGET_DPI` or better."""
    need = TARGET_DPI / DPI
    best = 0
    lo, hi = 1, 100_000
    while lo <= hi:
        mid = (lo + hi) // 2
        if tile_scale(label_w + TILE_GAP + mid, height, max_side, max_tokens) >= need:
            best, lo = mid, mid + 1
        else:
            hi = mid - 1
    return best


def tallest_dark_run_per_column(
    image: Image.Image, rows: Sequence[tuple[int, int]]
) -> NDArray[np.int64]:
    """Each column's tallest vertical run of dark pixels in the given row spans."""
    w = image.width
    tallest = np.zeros(w, dtype=np.int64)
    for top, bottom in rows:
        dark = ink(image.crop((0, top, w, bottom))) > 0.5
        run = np.zeros(w, dtype=np.int64)
        for row in dark:
            run = np.where(row, run + 1, 0)
            np.maximum(tallest, run, out=tallest)
    return tallest


def digit_height(column_run: NDArray[Any], x0: int, x1: int) -> int:
    """The page's digit stroke height: the median tallest dark run, over the figure
    columns ``[x0, x1)``, of the columns whose run is taller than a leader dot.
    Refused where no column is: nothing there to measure a gutter against."""
    runs = column_run[x0:x1]
    tall = runs[runs > MAX_DOT_RUN]
    if tall.size == 0:
        raise Refused(
            f"no figure stroke between x={x0} and x={x1} to measure a gutter against; "
            "check --figures"
        )
    return int(np.median(tall))


def split_bands(
    column_run: NDArray[Any],
    x0: int,
    x1: int,
    max_band: int,
    min_blank: int = MIN_BLANK_RUN,
) -> list[tuple[int, int]]:
    """Cut ``[x0, x1)`` into bands no wider than ``max_band``, only at blank columns.

    ``column_run`` is each column's tallest vertical run of dark pixels; a column is
    blank when that run is no taller than :data:`MAX_DOT_RUN`. A cut goes at the middle
    of the widest blank run, at least ``min_blank`` wide (``tile`` passes the page's
    digit height, at least :data:`MIN_BLANK_RUN`), in the right half of each band's
    allowance. A span with no such run there (a heading or a rule as tall as text,
    drawn across the columns, or figures packed with no gutter wider than a comma lane)
    is refused rather than cut through a figure or a heading.
    """
    bands: list[tuple[int, int]] = []
    start = x0
    while x1 - start > max_band:
        lo, hi = start + max_band // 2, start + max_band
        blank = column_run[lo:hi] <= MAX_DOT_RUN
        runs = [r for r in _runs(blank) if r[1] - r[0] >= min_blank]
        if not runs:
            raise Refused(
                f"no blank column between x={lo} and x={hi} to cut a band at; narrow "
                "--figures or raise the image limits"
            )
        s, e = max(runs, key=lambda r: (r[1] - r[0], r[0]))
        cut = lo + (s + e) // 2
        bands.append((start, cut))
        start = cut
    bands.append((start, x1))
    return bands


def cmd_tile(
    image_path: Path,
    label: tuple[int, int],
    header: tuple[int, int],
    body: tuple[int, int],
    figures: tuple[int, int],
    out: Path,
    max_side: int,
    max_tokens: int,
) -> int:
    """Set the state-label strip beside each band of figure columns.

    The image must be one ``render`` wrote (``p-NN.png``); its tiles are named
    ``p-NN-t-KK.png``, so tiles of two pages never share a name.
    """
    refuse_inside_checkout(out, "--out")
    m = _PAGE_IMAGE.fullmatch(image_path.name)
    if not m:
        raise InputError(f"--image {image_path} is not a page image named p-NN.png")
    if max_side < 1 or max_tokens < 1:
        raise InputError("--max-side and --max-tokens must be positive")
    with Image.open(image_path) as im:
        image = im.convert("L").copy()
    w, h = image.size
    for (a, b), what, limit in (
        (label, "--label", w),
        (figures, "--figures", w),
        (header, "--header", h),
        (body, "--body", h),
    ):
        if b > limit:
            raise InputError(f"{what} {a}:{b} runs past the image's edge ({limit})")
    label_w = label[1] - label[0]
    tile_h = (header[1] - header[0]) + TILE_GAP + (body[1] - body[0])
    max_band = _max_band(label_w, tile_h, max_side, max_tokens)
    if max_band < 1:
        raise Refused(
            f"a tile {tile_h} px tall with a {label_w} px label strip cannot read at "
            f"{TARGET_DPI} dpi under the image limits; tile a shorter --body"
        )
    column_run = tallest_dark_run_per_column(image, (header, body))
    height = digit_height(column_run, figures[0], figures[1])
    min_blank = max(MIN_BLANK_RUN, height)
    bands = split_bands(column_run, figures[0], figures[1], max_band, min_blank)
    out = _out_dir(out, "--out")
    tiles = []
    for k, (b0, b1) in enumerate(bands, 1):
        tile_w = label_w + TILE_GAP + (b1 - b0)
        tile = Image.new("L", (tile_w, tile_h), 255)
        x = 0
        for a, b in (label, (b0, b1)):
            tile.paste(image.crop((a, header[0], b, header[1])), (x, 0))
            tile.paste(
                image.crop((a, body[0], b, body[1])),
                (x, header[1] - header[0] + TILE_GAP),
            )
            x += b - a + TILE_GAP
        name = f"p-{m.group(1)}-t-{k:02d}.png"
        _save_png(tile, out / name)
        scale = tile_scale(tile_w, tile_h, max_side, max_tokens)
        tiles.append(
            {
                "file": name,
                "band": [b0, b1],
                "size": [tile_w, tile_h],
                "scale": round(scale, 4),
                "effective_dpi": round(DPI * scale, 1),
            }
        )
    record = {
        "image": str(image_path),
        "label": list(label),
        "header": list(header),
        "body": list(body),
        "figures": list(figures),
        "max_side": max_side,
        "max_tokens": max_tokens,
        "digit_height": height,
        "min_blank_run": min_blank,
        "tiles": tiles,
    }
    _write_text(out / "tiles.json", json.dumps(record, indent=1) + "\n")
    for t in tiles:
        print(f"{t['file']}: band {t['band']}, {t['effective_dpi']} dpi effective")
    return 0


# --- batches --------------------------------------------------------------------------


def _halves(image: Image.Image) -> tuple[Image.Image, Image.Image]:
    w, h = image.size
    cut_hi = int(h * (0.5 + HALF_OVERLAP / 2))
    cut_lo = int(h * (0.5 - HALF_OVERLAP / 2))
    return image.crop((0, 0, w, cut_hi)), image.crop((0, cut_lo, w, h))


def _copy_page(year: int, page: int, src_dir: Path, dst_dir: Path) -> list[str]:
    """Copy a page image and write its two halves; return the names written."""
    name = page_image_name(year, page)
    src = src_dir / name
    if not src.is_file():
        raise InputError(f"page image {src} does not exist (render it first)")
    _copy(src, dst_dir / name)
    with Image.open(src) as im:
        top, bottom = _halves(im.convert("L"))
    names = [name]
    for half, suffix in ((top, "-top"), (bottom, "-bottom")):
        half_name = page_image_name(year, page, suffix)
        _save_png(half, dst_dir / half_name)
        names.append(half_name)
    return names


def _spawn_line(prompt: Path) -> str:
    """The one line a reader is spawned with (SKILL.md: nothing is added to it)."""
    bad = control_characters(str(prompt))
    if bad:
        raise Refused(f"the prompt path {prompt!r} holds control characters {bad}")
    return f"Read {prompt} and follow it.\n"


def cmd_batch(
    year: int,
    map_path: Path,
    pages_dir: Path,
    table_pages: list[int],
    out: Path,
    per_batch: int,
) -> int:
    """Batch the map's states for section readers, about nine to a batch."""
    refuse_inside_checkout(out, "--out")
    refuse_inside_checkout(pages_dir, "--pages-dir")
    if not 1 <= per_batch <= MAX_PER_BATCH:
        raise InputError(f"--per-batch {per_batch} is outside 1-{MAX_PER_BATCH}")
    edition = edition_for(year)
    rows = read_state_map(map_path)
    problems = []
    for state, pages in rows:
        for page in pages:
            if not 1 <= page <= edition.pages:
                problems.append(f"{state}: page {page} is outside 1-{edition.pages}")
    if problems:
        raise InputError("state map: " + "; ".join(problems))
    shared = [
        f"{state} p. {page}"
        for state, pages in rows
        for page in pages
        if page in table_pages
    ]
    if shared:
        raise Refused(
            "a section reader may not be given a national-table page: "
            + ", ".join(shared)
            + ". Stop for the owner: a state section that shares a page with the table "
            "cannot be read blind this way."
        )
    template = _read_template(SECTION_TEMPLATE)
    template_check = template_problems(template)
    if template_check:
        raise Refused("section-reader template refused: " + "; ".join(template_check))
    out = _out_dir(out, "--out")
    readers = out / "readers"
    refuse_inside_checkout(readers, "readers directory")
    readers.mkdir()
    batches = [rows[i : i + per_batch] for i in range(0, len(rows), per_batch)]
    for k, chunk in enumerate(batches, 1):
        bdir = out / f"batch-{k:02d}"
        pdir = bdir / "pages"
        refuse_inside_checkout(pdir, "batch directory")
        pdir.mkdir(parents=True)
        lines = []
        images: list[str] = []
        for state, pages in chunk:
            names: list[str] = []
            for page in pages:
                names.extend(_copy_page(year, page, pages_dir, pdir))
            images.extend(names)
            lines.append(f"- {state}: " + ", ".join(names))
        reader_file = readers / f"batch-{k:02d}.tsv"
        prompt = bdir / "prompt.md"
        text = fill_template(
            template,
            {
                "year": str(year),
                "dpi": str(DPI),
                "pages_dir": str(pdir),
                "states": "\n".join(lines),
                "reader_file": str(reader_file),
                "header": "\t".join(READER_HEADER),
            },
        )
        _write_text(prompt, text)
        manifest = {
            "year": year,
            "batch": k,
            "states": [{"state": s, "pages": p} for s, p in chunk],
            "pages_dir": str(pdir),
            "images": images,
            "prompt": str(prompt),
            "reader_file": str(reader_file),
        }
        _write_text(bdir / "manifest.json", json.dumps(manifest, indent=1) + "\n")
        _write_text(bdir / "spawn.txt", _spawn_line(prompt))
        print(f"batch-{k:02d}: {len(chunk)} states, {len(images)} images")
    return 0


def read_cells(path: Path) -> list[tuple[str, str]]:
    """The re-read cells: ``<state>\\t<heading>`` per line, no digit in either."""
    rows: list[tuple[str, str]] = []
    problems: list[str] = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        fields = line.split("\t")
        if len(fields) != 2:
            problems.append(
                f"line {n}: {len(fields)} fields, not a state and a heading"
            )
            continue
        state, heading = fields
        if not _name_ok(state, _STATE_CHARS):
            problems.append(
                f"line {n}: state {state!r} is not letters, spaces and stops"
            )
        elif not _name_ok(heading, _HEADING_CHARS):
            problems.append(f"line {n}: heading {heading!r} carries a digit or symbol")
        else:
            rows.append((state, heading))
    if not rows and not problems:
        problems.append("the cell file is empty")
    if problems:
        raise InputError(f"cell file {path}: " + "; ".join(problems))
    return rows


def cmd_reread(year: int, cells_path: Path, images: Sequence[Path], out: Path) -> int:
    """One table re-reader job per cell, before an ``eye_check`` (D150 (1))."""
    refuse_inside_checkout(out, "--out")
    edition = edition_for(year)
    cells = read_cells(cells_path)
    for image in images:
        m = _TILE_IMAGE.fullmatch(image.name)
        if not m or not image.is_file():
            raise InputError(
                f"--images {image} is not a tile file named p-NN-t-KK.png (from tile)"
            )
        page, tile_no = int(m.group(1)), int(m.group(2))
        canonical = page_image_name(year, page, f"-t-{tile_no:02d}")
        if not (1 <= page <= edition.pages and 1 <= tile_no <= 99) or (
            image.name != canonical
        ):
            raise InputError(
                f"--images {image.name}: a tile's page must be within the edition's "
                f"pages 1-{edition.pages} and its tile number two digits, named as "
                "tile names them"
            )
    names_given = [image.name for image in images]
    twice = sorted({n for n in names_given if names_given.count(n) > 1})
    if twice:
        raise InputError(f"--images names a tile twice: {twice}")
    template = _read_template(TABLE_TEMPLATE)
    template_check = template_problems(template)
    if template_check:
        raise Refused("table-reader template refused: " + "; ".join(template_check))
    out = _out_dir(out, "--out")
    for k, (state, heading) in enumerate(cells, 1):
        jdir = out / f"cell-{k:02d}"
        pdir = jdir / "pages"
        refuse_inside_checkout(pdir, "job directory")
        pdir.mkdir(parents=True)
        names = []
        for image in images:
            _copy(image, pdir / image.name)
            names.append(image.name)
        prompt = jdir / "prompt.md"
        text = fill_template(
            template,
            {
                "year": str(year),
                "dpi": str(DPI),
                "pages_dir": str(pdir),
                "images": "\n".join(f"- {n}" for n in names),
                "state": state,
                "heading": heading,
                "answer_file": str(jdir / "answer.tsv"),
                "header": "\t".join(ANSWER_HEADER),
            },
        )
        _write_text(prompt, text)
        _write_text(jdir / "spawn.txt", _spawn_line(prompt))
        print(f"cell-{k:02d}: {state} / {heading}")
    return 0


#: The fewest fields a reader row may carry before ``pad`` restores its trailing
#: blanks: state, printing, page and label are never blank.
MIN_READER_FIELDS = 4


def pad_reader_file(text: str) -> tuple[str, int]:
    """Restore the trailing blank fields a reader's file lost; return it and the count.

    A reader that writes through a tool which strips trailing whitespace loses the tab
    before a blank ``unclear`` (and a blank figure's, on a heading printed with no
    figure). Fields are positional, so a row short of the header's six is restored by
    appending blanks, and nothing else in the file is changed. The header must be
    :data:`READER_HEADER` exactly; a row with more fields than the header, or fewer than
    :data:`MIN_READER_FIELDS`, is refused, as a blank line is.
    """
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    if not lines or lines[0] != "\t".join(READER_HEADER):
        raise InputError(
            "the first line is not the reader-file header (check for a BOM or CRLF "
            "line ends)"
        )
    width = len(READER_HEADER)
    out = [lines[0]]
    padded = 0
    problems = []
    for n, line in enumerate(lines[1:], 2):
        fields = line.split("\t")
        if not MIN_READER_FIELDS <= len(fields) <= width:
            problems.append(f"line {n}: {len(fields)} fields")
            continue
        if len(fields) < width:
            padded += 1
            line += "\t" * (width - len(fields))
        out.append(line)
    if problems:
        raise InputError("; ".join(problems))
    return "\n".join(out) + "\n", padded


def _reader_rows(text: str) -> list[list[str]]:
    """A padded reader file's rows, header excluded."""
    return [line.split("\t") for line in text.split("\n")[1:] if line]


def _reading(rows: Sequence[list[str]]) -> list[tuple[str, ...]]:
    """What a state's rows read: every row's printing, page, label and figure, and a
    note's text. A figure row's ``unclear`` (a doubt about a digit) is set aside: a
    re-read that gives the same figure without the doubt reads the same, and one that
    gives a different figure reads differently."""
    return sorted((*r[1:5], r[5] if r[1] == "footnote" else "") for r in rows)


def cmd_pad(reader_dirs: Sequence[Path], out: Path) -> int:
    """Assemble ``match``'s reader input from one or more readers directories.

    Each file is copied with its missing trailing blank fields restored, as
    ``r<i>-<name>`` for the ``i``-th directory, so two batch runs' ``batch-01.tsv``
    never collide. A state read in a later directory (a re-read) replaces its rows from
    every earlier one; each such state is printed with whether the re-read reads its
    lines the same. Any change reads differently, and stops for the owner (owner ruling
    on #819 round 2): a different figure, even where the earlier read doubted it, a line
    added or dropped, a changed label or note. Only the text of a figure's doubt is set
    aside, so the same figures read the same whatever either read doubted.
    A state in two files of one directory is refused, as ``match`` would refuse it.
    """
    refuse_inside_checkout(out, "--out")
    padded: list[tuple[int, str, list[list[str]], int]] = []
    problems = []
    for i, d in enumerate(reader_dirs, 1):
        found = sorted(d.glob("*.tsv"))
        if not found:
            raise InputError(f"--readers {d} holds no *.tsv file")
        for f in found:
            try:
                text, count = pad_reader_file(f.read_text(encoding="utf-8"))
            except InputError as exc:
                problems.append(f"{f}: {exc}")
                continue
            padded.append((i, f.name, _reader_rows(text), count))
    if problems:
        raise InputError("reader files refused: " + "; ".join(problems))
    file_of: dict[tuple[int, str], str] = {}
    rows_of: dict[tuple[int, str], list[list[str]]] = {}
    for i, name, rows, _ in padded:
        for row in rows:
            key = (i, row[0])
            if file_of.setdefault(key, name) != name:
                raise InputError(
                    f"{row[0]} is in two files of --readers {reader_dirs[i - 1]}: "
                    f"{file_of[key]} and {name}"
                )
            rows_of.setdefault(key, []).append(row)
    latest: dict[str, int] = {}
    for i, state in rows_of:
        latest[state] = max(i, latest.get(state, 0))
    out = _out_dir(out, "--out")
    for i, name, rows, count in padded:
        kept = [r for r in rows if latest[r[0]] == i]
        if not kept:
            print(f"r{i}-{name}: every state read again later; not copied")
            continue
        body = "".join("\t".join(r) + "\n" for r in kept)
        _write_text(out / f"r{i}-{name}", "\t".join(READER_HEADER) + "\n" + body)
        print(f"r{i}-{name}: {count} rows padded")
    for i, state in sorted(rows_of, key=lambda k: (k[1], k[0])):
        if i == latest[state]:
            continue
        same = _reading(rows_of[(i, state)]) == _reading(
            rows_of[(latest[state], state)]
        )
        verdict = "reads the same" if same else "READS DIFFERENTLY: stop for the owner"
        print(f"{state}: read again in --readers #{latest[state]}; {verdict}")
    return 0


# --- command line ---------------------------------------------------------------------


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="clerk_scan_read.py",
        description="render, tile and batch a scanned Clerk edition for blind readers",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    r = sub.add_parser("render", help="render pages upright and deskewed at 300 dpi")
    r.add_argument("--year", type=int, required=True)
    r.add_argument("--pdf", type=Path, required=True)
    r.add_argument("--pages", required=True, metavar="SPEC")
    r.add_argument("--out", type=Path, required=True)
    r.add_argument("--rotate", type=int, choices=(0, 90, 180, 270))
    r.add_argument("--max-skew", type=float, default=SKEW_LIMIT, metavar="DEGREES")
    t = sub.add_parser("tile", help="set the state-label strip beside each figure band")
    t.add_argument("--image", type=Path, required=True)
    for name in ("label", "header", "body", "figures"):
        t.add_argument(f"--{name}", required=True, metavar="A:B")
    t.add_argument("--out", type=Path, required=True)
    t.add_argument("--max-side", type=int, default=MAX_SIDE)
    t.add_argument("--max-tokens", type=int, default=MAX_TOKENS)
    b = sub.add_parser("batch", help="batch states for blind section readers")
    b.add_argument("--year", type=int, required=True)
    b.add_argument("--map", type=Path, required=True)
    b.add_argument("--pages-dir", type=Path, required=True)
    src = b.add_mutually_exclusive_group(required=True)
    src.add_argument("--table-pages", metavar="SPEC")
    src.add_argument("--edition-tsv", type=Path)
    b.add_argument("--out", type=Path, required=True)
    b.add_argument("--per-batch", type=int, default=PER_BATCH)
    pd = sub.add_parser(
        "pad", help="assemble match's reader input, trailing blank fields restored"
    )
    pd.add_argument("--readers", type=Path, required=True, action="append")
    pd.add_argument("--out", type=Path, required=True)
    rr = sub.add_parser("reread", help="jobs for blind table re-readers")
    rr.add_argument("--year", type=int, required=True)
    rr.add_argument("--cells", type=Path, required=True)
    rr.add_argument("--images", type=Path, nargs="+", required=True)
    rr.add_argument("--out", type=Path, required=True)
    return parser


def run(argv: Sequence[str] | None = None, rasterize: Rasterizer = pdftoppm) -> int:
    args = _parser().parse_args(argv)
    if args.command == "render":
        return cmd_render(
            args.year,
            args.pdf,
            args.pages,
            args.out,
            args.rotate,
            rasterize,
            args.max_skew,
        )
    if args.command == "tile":
        return cmd_tile(
            args.image,
            parse_span(args.label, "--label"),
            parse_span(args.header, "--header"),
            parse_span(args.body, "--body"),
            parse_span(args.figures, "--figures"),
            args.out,
            args.max_side,
            args.max_tokens,
        )
    if args.command == "batch":
        edition = edition_for(args.year)
        if args.table_pages is not None:
            table_pages = parse_pages(args.table_pages, edition.pages)
        else:
            table_pages = read_table_pages_from_edition_tsv(args.edition_tsv, args.year)
        return cmd_batch(
            args.year, args.map, args.pages_dir, table_pages, args.out, args.per_batch
        )
    if args.command == "pad":
        return cmd_pad(args.readers, args.out)
    return cmd_reread(args.year, args.cells, args.images, args.out)


def main(argv: Sequence[str] | None = None) -> int:
    try:
        return run(argv)
    except Refused as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except (
        OSError,
        ValueError,
        subprocess.SubprocessError,
        Image.DecompressionBombError,
    ) as exc:
        # A file that cannot be read, decoded or opened as an image (OSError covers
        # PIL's UnidentifiedImageError, ValueError a UnicodeDecodeError): an input
        # error, never exit 1, which means a guard refused.
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
