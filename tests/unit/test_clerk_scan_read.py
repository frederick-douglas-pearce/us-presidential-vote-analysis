"""Tests for ``scripts/clerk_scan_read.py``, the scanned-edition reading aid (#819).

The script is loaded by path, as ``clerk_crosscheck.py`` is. Every image is generated
here with Pillow (its bundled FreeType font draws real glyphs); no Clerk page, no PDF
and no system binary is used.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import json
import random
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import pytest
from PIL import Image, ImageDraw, ImageFont

from usvote.clerk.match import READER_HEADER
from usvote.clerk.sources import EDITIONS_BY_YEAR
from usvote.transcription import edition_dir, read_transcription

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "clerk_scan_read.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("clerk_scan_read", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["clerk_scan_read"] = module
    spec.loader.exec_module(module)
    return module


tool = _load()

STATES = [
    "Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado",
    "Connecticut", "Delaware", "District of Columbia", "Florida", "Georgia", "Hawaii",
    "Idaho", "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky", "Louisiana", "Maine",
]  # fmt: skip


def _font(size: int) -> ImageFont.FreeTypeFont:
    font = ImageFont.load_default(size=size)
    assert isinstance(font, ImageFont.FreeTypeFont), "Pillow lacks FreeType"
    return font


def table_page(
    width: int = 1700, height: int = 1450, *, labels: bool = True, rows: int = 20
) -> tuple[Image.Image, list[tuple[int, int]]]:
    """An invented national-table page, and the x-spans of every figure drawn.

    Title-case state labels with dot leaders, three comma-grouped figure columns with
    gutters, and column headings; ``labels=False`` draws the figures alone. Its twenty
    rows carry the upright evidence real pages do (above ``MIN_UPRIGHT_WEIGHT``).
    """
    rnd = random.Random(7)
    image = Image.new("L", (width, height), 255)
    draw = ImageDraw.Draw(image)
    font, head = _font(34), _font(40)
    spans: list[tuple[int, int]] = []
    if labels:
        draw.text(
            (100, 60), "Popular vote for presidential electors", font=head, fill=0
        )
        for i, heading in enumerate(("Democratic", "Republican", "Libertarian")):
            draw.text((620 + i * 360, 150), heading, font=font, fill=0)
    y = 230
    for state in STATES[:rows]:
        if labels:
            draw.text(
                (60, y), state + " " + "." * max(2, 24 - len(state)), font=font, fill=0
            )
        for i in range(3):
            text = f"{rnd.randint(1000, 9_999_999):,}"
            w = int(draw.textlength(text, font=font))
            x = 620 + i * 360 + 300 - w
            draw.text((x, y), text, font=font, fill=0)
            spans.append((x, x + w))
        y += 52
    return image, spans


@pytest.fixture(scope="module")
def table() -> Image.Image:
    return table_page()[0]


# --- the corpus and the import graph --------------------------------------------------


def import_problems(source: str) -> list[str]:
    """What the script's import allow-list forbids in ``source``."""
    problems: list[str] = []
    tree = ast.parse(source)
    for node in ast.walk(tree):
        modules: list[str] = []
        if isinstance(node, ast.Import):
            modules = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            modules = [node.module or ""]
            if node.level:
                problems.append("relative import")
            for alias in node.names:
                if alias.name in ("environ", "getenv", "environb", "__import__"):
                    problems.append(f"imports {alias.name}")
        for name in modules:
            if name.split(".")[0] in ("usvote", "importlib") and name != (
                "usvote.clerk.sources"
            ):
                problems.append(f"imports {name}")
        if isinstance(node, ast.Name) and node.id == "__import__":
            problems.append("uses __import__")
        if isinstance(node, (ast.Name, ast.Attribute)):
            ident = node.id if isinstance(node, ast.Name) else node.attr
            if ident in ("environ", "getenv", "environb"):
                problems.append(f"reads the environment ({ident})")
    if "USVOTE_CLERK_CORPUS_DIR" in source:
        problems.append("names USVOTE_CLERK_CORPUS_DIR")
    return problems


def test_the_script_imports_only_the_catalog_from_the_package() -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    assert import_problems(source) == []
    imported = {
        n.module
        for n in ast.walk(ast.parse(source))
        if isinstance(n, ast.ImportFrom) and (n.module or "").startswith("usvote")
    }
    assert imported == {"usvote.clerk.sources"}
    for forbidden in (
        "usvote.clerk.config",
        "usvote.clerk.scrape",
        "usvote.transcription",
        "usvote.transcription_checks",
    ):
        assert forbidden not in imported


@pytest.mark.parametrize(
    "planted",
    [
        "from usvote.clerk.config import x",
        "import usvote.clerk.scrape",
        "from usvote.transcription import read_transcription",
        "from usvote import transcription_checks",
        "import importlib",
        "m = __import__('usvote.clerk.scrape')",
        "import os\nd = os.environ['X']",
        "from os import getenv",
        "name = 'USVOTE_CLERK_CORPUS_DIR'",
    ],
)
def test_the_import_scan_catches_a_planted_way_in(planted: str) -> None:
    """Twin of the test above: each forbidden way in is seen."""
    source = SCRIPT.read_text(encoding="utf-8") + "\n" + planted + "\n"
    assert import_problems(source)


# --- the checkout guard ---------------------------------------------------------------


def test_a_path_in_this_repository_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    assert tool.checkout_holding(REPO / "scan-out-never-created") == tool.REPO_ROOT
    monkeypatch.chdir(REPO / "tests")
    assert tool.checkout_holding(Path("../scan-out-relative")) == tool.REPO_ROOT


def test_the_script_root_is_the_repository_root() -> None:
    assert tool.REPO_ROOT == REPO


@pytest.mark.parametrize("git_entry", ["dir", "file"])
def test_a_path_in_another_checkout_is_refused(tmp_path: Path, git_entry: str) -> None:
    """A clone (``.git`` directory) or a worktree (``.git`` file) anywhere above."""
    checkout = tmp_path / "other"
    checkout.mkdir()
    if git_entry == "dir":
        (checkout / ".git").mkdir()
    else:
        (checkout / ".git").write_text("gitdir: /elsewhere\n")
    assert tool.checkout_holding(checkout / "deep" / "out") == checkout
    assert tool.checkout_holding(tmp_path / "plain") is None


def test_a_symlinked_directory_into_the_repo_is_refused(tmp_path: Path) -> None:
    link = tmp_path / "link"
    link.symlink_to(REPO / "scan-out-never-created", target_is_directory=True)
    with pytest.raises(tool.Refused):
        tool.refuse_inside_checkout(link / "out", "--out")


@pytest.mark.parametrize("writer", ["text", "png", "copy"])
def test_a_symlinked_file_into_the_repo_is_not_written(
    tmp_path: Path, writer: str
) -> None:
    """Each per-file writer guards the file it writes, not only its directory."""
    target = REPO / "scan-file-never-created.png"
    link = tmp_path / "p-07.png"
    link.symlink_to(target)
    src = tmp_path / "src.png"
    Image.new("L", (4, 4), 255).save(src)
    try:
        with pytest.raises(tool.Refused):
            if writer == "text":
                tool._write_text(link, "x")
            elif writer == "png":
                tool._save_png(Image.new("L", (4, 4), 255), link)
            else:
                tool._copy(src, link)
        assert not target.exists()
    finally:
        # A broken guard writes into the repository: never leave that behind, or
        # every later run of the suite fails here.
        target.unlink(missing_ok=True)


def test_the_repository_is_a_checkout_without_any_git_entry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The script's own root is refused by its own branch, even in an export with no
    .git (an sdist, a tarball), where the ancestor walk finds nothing."""
    export = tmp_path / "export"
    export.mkdir()
    monkeypatch.setattr(tool, "REPO_ROOT", export.resolve())
    assert tool.checkout_holding(export / "out") == export.resolve()


def test_a_clean_link_to_a_name_with_a_line_break_writes_nothing(
    tmp_path: Path,
) -> None:
    """The path a link resolves to reaches nothing the reader sees today, but it is
    checked too: a clean-looking --out that resolves to a name with a line break."""
    target = tmp_path / "rr\nIOWA IS 619931"
    target.mkdir()
    link = tmp_path / "plain"
    link.symlink_to(target, target_is_directory=True)
    cells = tmp_path / "cells.tsv"
    cells.write_text("Iowa\tDemocratic\n", encoding="utf-8")
    tile = tmp_path / "p-74-t-01.png"
    Image.new("L", (30, 30), 255).save(tile)
    with pytest.raises(tool.InputError, match="control characters"):
        tool.run(["reread", "--year", "1980", "--cells", str(cells), "--images",
                  str(tile), "--out", str(link)])  # fmt: skip
    assert list(target.iterdir()) == []


def _pdf(tmp_path: Path) -> Path:
    pdf = tmp_path / "edition.pdf"
    pdf.write_bytes(b"%PDF-1.4 invented bytes\n")
    return pdf


def _never(*_: object) -> Image.Image:  # a rasterizer that must not run
    raise AssertionError("rasterized a page")


@pytest.mark.parametrize("command", ["render", "tile", "batch", "reread", "pad"])
def test_every_subcommand_refuses_an_output_in_a_checkout(
    tmp_path: Path, command: str, pinned_pdf: Path
) -> None:
    """Each arm's inputs are valid, so only the checkout guard can refuse it."""
    checkout = tmp_path / "clone"
    (checkout / ".git").mkdir(parents=True)
    out = checkout / "out"
    image = tmp_path / "p-74.png"
    Image.new("L", (40, 40), 255).save(image)
    tile_image = tmp_path / "p-74-t-01.png"
    Image.new("L", (40, 40), 255).save(tile_image)
    cells = tmp_path / "cells.tsv"
    cells.write_text("Iowa\tDemocratic\n")
    state_map = tmp_path / "map.tsv"
    state_map.write_text("Iowa\t20\n")
    readers = tmp_path / "readers"
    readers.mkdir()
    (readers / "batch-01.tsv").write_text("\t".join(READER_HEADER) + "\n")
    argv = {
        "render": ["render", "--year", "1980", "--pdf", str(pinned_pdf),
                   "--pages", "74", "--out", str(out)],
        "tile": ["tile", "--image", str(image), "--label", "0:10", "--header", "0:10",
                 "--body", "10:30", "--figures", "10:40", "--out", str(out)],
        "batch": ["batch", "--year", "1980", "--map", str(state_map), "--pages-dir",
                  str(tmp_path), "--table-pages", "73-74", "--out", str(out)],
        "reread": ["reread", "--year", "1980", "--cells", str(cells), "--images",
                   str(tile_image), "--out", str(out)],
        "pad": ["pad", "--readers", str(readers), "--out", str(out)],
    }[command]  # fmt: skip
    with pytest.raises(tool.Refused, match="lies in the git checkout"):
        tool.run(argv, rasterize=_never)
    assert not out.exists()


def test_batch_refuses_a_pages_dir_in_a_checkout(tmp_path: Path) -> None:
    checkout = tmp_path / "clone"
    (checkout / ".git").mkdir(parents=True)
    state_map = tmp_path / "map.tsv"
    state_map.write_text("Iowa\t20\n")
    with pytest.raises(tool.Refused, match="lies in the git checkout"):
        tool.run(
            [
                "batch",
                "--year",
                "1980",
                "--map",
                str(state_map),
                "--pages-dir",
                str(checkout / "pages"),
                "--table-pages",
                "73-74",
                "--out",
                str(tmp_path / "out"),
            ]  # fmt: skip
        )


# --- render ---------------------------------------------------------------------------


def test_render_refuses_a_pdf_off_its_pin_before_rasterizing(tmp_path: Path) -> None:
    calls: list[int] = []

    def spy(pdf: Path, page: int, dpi: int, workdir: Path) -> Image.Image:
        calls.append(page)
        return Image.new("L", (10, 10), 255)

    out = tmp_path / "out"
    with pytest.raises(tool.Refused, match="not the catalog's pin"):
        tool.run(
            [
                "render",
                "--year",
                "1980",
                "--pdf",
                str(_pdf(tmp_path)),
                "--pages",
                "74",
                "--out",
                str(out),
            ],  # fmt: skip
            rasterize=spy,
        )
    assert calls == []
    assert not out.exists()


@pytest.mark.parametrize(
    ("year", "pages"), [(1979, "1"), (1980, "0"), (1980, "80"), (1980, "74-73")]
)
def test_render_refuses_an_unknown_year_or_page(
    tmp_path: Path, year: int, pages: str
) -> None:
    with pytest.raises(tool.InputError):
        tool.run(
            [
                "render",
                "--year",
                str(year),
                "--pdf",
                str(_pdf(tmp_path)),
                "--pages",
                pages,
                "--out",
                str(tmp_path / "out"),
            ],  # fmt: skip
            rasterize=_never,
        )


def test_render_reads_the_pin_from_the_catalog() -> None:
    assert tool.edition_for(1980) is EDITIONS_BY_YEAR[1980]


@pytest.fixture
def pinned_pdf(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An invented PDF, and 1980's catalog edition pinned to its bytes; every other
    year keeps its real pin."""
    pdf = _pdf(tmp_path)
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    pinned = EDITIONS_BY_YEAR[1980]._replace(sha256=digest)
    real = tool.edition_for
    monkeypatch.setattr(
        tool, "edition_for", lambda year: pinned if year == 1980 else real(year)
    )
    return pdf


def _raster(image: Image.Image) -> Callable[[Path, int, int, Path], Image.Image]:
    return lambda pdf, page, dpi, workdir: image.copy()


def test_render_writes_upright_pages_and_their_record(
    tmp_path: Path, pinned_pdf: Path, table: Image.Image
) -> None:
    tilted = table.rotate(
        0.6, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=255
    )
    out = tmp_path / "out"
    code = tool.cmd_render(
        1980, pinned_pdf, "73-74", out, None, _raster(tilted.rotate(90, expand=True))
    )
    assert code == 0
    record = json.loads((out / "render.json").read_text())
    assert [p["file"] for p in record["pages"]] == ["p-73.png", "p-74.png"]
    for p in record["pages"]:
        assert p["quarter_turns"] == 3
        assert p["skew_degrees"] == pytest.approx(-0.6, abs=0.05)
        assert p["rotate_given"] is False
    assert record["refused"] == []
    for name in ("p-73.png", "p-74.png"):
        with Image.open(out / name) as written:
            assert_upright_and_level(written)


def test_render_refuses_a_page_it_cannot_set_upright_unless_given(
    tmp_path: Path, pinned_pdf: Path
) -> None:
    digits, _ = table_page(labels=False)
    code = tool.cmd_render(
        1980, pinned_pdf, "74", tmp_path / "a", None, _raster(digits)
    )
    assert code == 1
    record = json.loads((tmp_path / "a" / "render.json").read_text())
    assert record["pages"] == [] and record["refused"][0]["page"] == 74
    code = tool.cmd_render(1980, pinned_pdf, "74", tmp_path / "b", 0, _raster(digits))
    assert code == 0
    record = json.loads((tmp_path / "b" / "render.json").read_text())
    assert record["pages"][0]["rotate_given"] is True


# Each skew is planted under two quarter turns, and each turn takes three skews: the
# rotation and the skew are recovered together, on the generated table page.
_SKEWS = (-1.45, -0.79, -0.3, 0.0, 0.53, 1.2)
_GRID = [(turn, _SKEWS[(turn + 2 * j) % 6]) for turn in range(4) for j in range(3)]


def assert_upright_and_level(image: Image.Image) -> None:
    """The image itself reads upright (letters and comma tails) and level (0.05 deg)."""
    cues = tool.upright_cues(tool.ink(image))
    assert (
        cues.score > tool.MIN_UPRIGHT_SCORE and cues.weight >= tool.MIN_UPRIGHT_WEIGHT
    )
    assert cues.tail > 0
    assert abs(tool.measure_skew(image)) <= 0.05


def test_the_grid_plants_every_turn_and_every_skew() -> None:
    assert {t for t, _ in _GRID} == {0, 1, 2, 3}
    assert {s for _, s in _GRID} == set(_SKEWS)


@pytest.mark.parametrize(("turn", "skew"), _GRID)
def test_render_recovers_a_planted_turn_and_skew(
    table: Image.Image, turn: int, skew: float
) -> None:
    planted = table.rotate(
        skew, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=255
    ).rotate(90 * turn, expand=True)
    image, how = tool.set_upright(planted, None)
    assert (turn + how.quarter_turns) % 4 == 0  # exact
    assert how.skew == pytest.approx(-skew, abs=0.05)  # the plan's tolerance
    assert_upright_and_level(image)  # the page itself, not only its record


def test_a_page_of_figures_alone_is_not_set_upright_unaided() -> None:
    digits, _ = table_page(labels=False)
    with pytest.raises(tool.Refused, match="upright from upside down"):
        tool.set_upright(digits, None)


@pytest.mark.parametrize("skew", [-2.5, 1.6, 2.0, 2.5])
def test_a_skew_beyond_the_search_is_refused(table: Image.Image, skew: float) -> None:
    """The wide search's refusal, including skews whose half-size search alone would
    peak inside the range (2.0, 2.5)."""
    planted = table.rotate(
        skew, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=255
    )
    with pytest.raises(tool.Refused, match="beyond the search range"):
        tool.measure_skew(planted)


def test_a_best_angle_on_the_edge_is_refused(
    table: Image.Image, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The edge refusal, apart from the wide search: the wide search reads level, the
    half-size search its edge."""
    picks = iter([0.0, -tool.SKEW_LIMIT])
    monkeypatch.setattr(tool, "_best_angle", lambda image, angles: next(picks))
    with pytest.raises(tool.Refused, match="at the search's edge"):
        tool.measure_skew(table)


def test_a_blank_page_is_refused_as_blank() -> None:
    blank = Image.new("L", (1700, 1450), 255)
    with pytest.raises(tool.Refused, match="blank page"):
        tool.set_upright(blank, None)
    with pytest.raises(tool.Refused, match="blank page"):
        tool.set_upright(blank, 0)


def test_a_tie_goes_to_the_angle_nearest_level() -> None:
    blank = Image.new("L", (200, 200), 255)
    assert tool._best_angle(blank, [-3.0, -1.0, 0.0, 2.0]) == 0.0


# --- tile ---------------------------------------------------------------------------

_LABEL, _HEADER, _BODY, _FIGURES = (40, 600), (140, 200), (220, 1290), (600, 1700)


def _tile(
    tmp_path: Path, image: Image.Image, name: str = "p-74.png", **caps: int
) -> tuple[Path, dict[str, object]]:
    src = tmp_path / name
    image.save(src)
    out = tmp_path / "tiles"
    code = tool.cmd_tile(
        src, _LABEL, _HEADER, _BODY, _FIGURES, out,
        caps.get("max_side", tool.MAX_SIDE), caps.get("max_tokens", tool.MAX_TOKENS),
    )  # fmt: skip
    assert code == 0
    return out, json.loads((out / "tiles.json").read_text())


def _assert_tile_shows(
    tile: Image.Image, image: Image.Image, band: tuple[int, int]
) -> None:
    """The tile is the label strip beside the band, header above body, pixel for pixel."""
    head_h, gap = _HEADER[1] - _HEADER[0], tool.TILE_GAP
    body_h = _BODY[1] - _BODY[0]
    lw = _LABEL[1] - _LABEL[0]
    bx = lw + gap
    for (x0, x1), tx in ((_LABEL, 0), (band, bx)):
        w = x1 - x0
        assert tile.crop((tx, 0, tx + w, head_h)).tobytes() == (
            image.crop((x0, _HEADER[0], x1, _HEADER[1])).tobytes()
        )
        top = head_h + gap
        assert tile.crop((tx, top, tx + w, top + body_h)).tobytes() == (
            image.crop((x0, _BODY[0], x1, _BODY[1])).tobytes()
        )


def test_tiles_cover_every_band_and_carry_the_strip(tmp_path: Path) -> None:
    image, spans = table_page()
    out, record = _tile(tmp_path, image, max_side=1000, max_tokens=1000)
    tiles = record["tiles"]
    assert isinstance(tiles, list) and len(tiles) > 1
    bands = [tuple(t["band"]) for t in tiles]
    assert bands[0][0] == _FIGURES[0] and bands[-1][1] == _FIGURES[1]
    assert all(a[1] == b[0] for a, b in zip(bands, bands[1:], strict=False))
    for cut in (b[0] for b in bands[1:]):
        assert not any(x0 < cut < x1 for x0, x1 in spans), (
            f"cut at {cut} splits a figure"
        )
    assert [t["file"] for t in tiles] == [
        f"p-74-t-{k:02d}.png" for k in range(1, len(tiles) + 1)
    ]
    for t, band in zip(tiles, bands, strict=True):
        with Image.open(out / t["file"]) as im:
            _assert_tile_shows(im, image, band)
            scale = tool.tile_scale(im.width, im.height, 1000, 1000)
        assert tool.DPI * scale >= tool.TARGET_DPI
        assert t["effective_dpi"] >= tool.TARGET_DPI


def test_one_tile_when_the_band_fits(tmp_path: Path) -> None:
    image, _ = table_page()
    out, record = _tile(tmp_path, image)
    tiles = record["tiles"]
    assert isinstance(tiles, list) and [t["band"] for t in tiles] == [list(_FIGURES)]
    with Image.open(out / "p-74-t-01.png") as im:
        _assert_tile_shows(im, image, _FIGURES)


def test_a_heading_across_the_columns_is_never_cut(tmp_path: Path) -> None:
    """A heading that spans the gutters leaves no blank column: the cut is refused."""
    image, _ = table_page()
    ImageDraw.Draw(image).rectangle((600, 150, 1700, 160), fill=0)
    with pytest.raises(tool.Refused, match="no blank column"):
        _tile(tmp_path, image, max_side=1000, max_tokens=1000)


def test_specks_in_a_gutter_still_allow_a_cut(tmp_path: Path) -> None:
    image, spans = table_page()
    draw = ImageDraw.Draw(image)
    rnd = random.Random(3)
    for _ in range(400):  # scanner noise: single dark pixels over the figure area
        x, y = rnd.randrange(600, 1700), rnd.randrange(220, 1290)
        draw.point((x, y), fill=0)
    _, record = _tile(tmp_path, image, max_side=1000, max_tokens=1000)
    tiles = record["tiles"]
    assert isinstance(tiles, list) and len(tiles) > 1
    for cut in (t["band"][0] for t in tiles[1:]):
        assert not any(x0 < cut < x1 for x0, x1 in spans)


def test_dot_leaders_through_the_gutters_still_allow_a_cut(tmp_path: Path) -> None:
    """1976's table prints leaders through its empty cells, across every gutter."""
    image, spans = table_page()
    draw = ImageDraw.Draw(image)
    for y in range(250, 1290, 52):
        for x in range(600, 1700, 9):
            draw.rectangle((x, y, x + 2, y + 2), fill=0)  # a leader dot, 3 px
    _, record = _tile(tmp_path, image, max_side=1000, max_tokens=1000)
    tiles = record["tiles"]
    assert isinstance(tiles, list) and len(tiles) > 1
    for cut in (t["band"][0] for t in tiles[1:]):
        assert not any(x0 < cut < x1 for x0, x1 in spans)


def test_tile_takes_only_a_rendered_page(tmp_path: Path) -> None:
    image, _ = table_page()
    with pytest.raises(tool.InputError, match="p-NN.png"):
        _tile(tmp_path, image, name="table.png")


def test_an_over_tall_tile_is_refused(tmp_path: Path) -> None:
    image, _ = table_page()
    with pytest.raises(tool.Refused, match="cannot read"):
        _tile(tmp_path, image, max_side=400, max_tokens=200)
    assert not (tmp_path / "tiles").exists()


def test_a_band_with_no_blank_column_is_refused() -> None:
    import numpy as np

    with pytest.raises(tool.Refused, match="no blank column"):
        tool.split_bands(np.full(500, 50), 0, 500, 100)


def test_a_blank_run_narrower_than_a_gutter_is_not_cut_at() -> None:
    import numpy as np

    dark = np.full(500, 50)
    dark[70 : 70 + tool.MIN_BLANK_RUN - 1] = 0
    with pytest.raises(tool.Refused, match="no blank column"):
        tool.split_bands(dark, 0, 500, 100)
    dark[70 : 70 + tool.MIN_BLANK_RUN] = 0
    assert tool.split_bands(dark, 0, 120, 100)[0][1] == 70 + tool.MIN_BLANK_RUN // 2


def test_the_area_cap_scales_a_tile() -> None:
    assert tool.tile_scale(100, 100, 2576, 4784) == 1.0
    assert tool.tile_scale(5152, 100, 2576, 1_000_000) == pytest.approx(0.5)
    by_area = tool.tile_scale(2000, 2000, 10_000, 1000)
    assert by_area == pytest.approx((1000 * 28 * 28 / 4_000_000) ** 0.5)


# --- batch ----------------------------------------------------------------------------


def _pages_dir(tmp_path: Path, pages: list[int]) -> Path:
    d = tmp_path / "pages"
    d.mkdir()
    for p in pages:
        Image.new("L", (60, 80), 255).save(d / tool.page_image_name(1980, p))
    return d


def _map(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "map.tsv"
    path.write_text(text, encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "text",
    [
        "Iowa\t20\t1,234\n",  # a third field
        "Iowa\n",  # no pages
        "\t20\n",  # no state
        "Iowa 1976\t20\n",  # a digit in the state
        "Iowa\t20a\n",  # not a whole number
        "Iowa\t２０\n",  # not ASCII
        "Iowa\t20\nIowa\t21\n",  # a state twice
        " Iowa\t20\n",  # padding
        "",  # empty
    ],
)
def test_the_state_map_is_strict(tmp_path: Path, text: str) -> None:
    with pytest.raises(tool.InputError):
        tool.read_state_map(_map(tmp_path, text))


def test_the_state_map_reads_a_state_and_its_pages(tmp_path: Path) -> None:
    rows = tool.read_state_map(_map(tmp_path, "District of Columbia\t20,21\n"))
    assert rows == [("District of Columbia", [20, 21])]


def _batch(tmp_path: Path, map_text: str, pages: list[int], **kw: object) -> int:
    pages_dir = _pages_dir(tmp_path, pages)
    argv = ["batch", "--year", "1980", "--map", str(_map(tmp_path, map_text)),
            "--pages-dir", str(pages_dir), "--out", str(tmp_path / "out")]  # fmt: skip
    if "edition_tsv" in kw:
        argv += ["--edition-tsv", str(kw["edition_tsv"])]
    else:
        argv += ["--table-pages", str(kw.get("table_pages", "73-74"))]
    if "per_batch" in kw:
        argv += ["--per-batch", str(kw["per_batch"])]
    code: int = tool.run(argv)
    return code


@pytest.mark.parametrize(
    ("map_text", "pages", "table"),
    [
        ("Iowa\t20\nTexas\t72,73\n", [20, 72, 73], "73-74"),  # ends on its first page
        ("Iowa\t20\nTexas\t74,75\n", [20, 74, 75], "73-74"),  # starts on its last
        ("Texas\t73\n", [73], "72-74"),  # the middle page of a three-page table
    ],
)
def test_batch_refuses_a_national_table_page(
    tmp_path: Path, map_text: str, pages: list[int], table: str
) -> None:
    with pytest.raises(tool.Refused, match="(?i)stop for the owner"):
        _batch(tmp_path, map_text, pages, table_pages=table)
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize(
    "map_text", ["Iowa\t20\t1,234\n", "Iowa 1976\t20\n", "Iowa\t20\nIowa\t20\n"]
)
def test_batch_reads_the_map_strictly(tmp_path: Path, map_text: str) -> None:
    """The strict map through the command itself, not only its reader."""
    with pytest.raises(tool.InputError, match="state map"):
        _batch(tmp_path, map_text, [20])
    assert not (tmp_path / "out").exists()


def _options(command: str) -> set[str]:
    parser = tool._parser()
    sub = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
    return {o for a in sub.choices[command]._actions for o in a.option_strings}


def test_batch_and_reread_take_no_edition_directory_or_table_argument() -> None:
    """#819: batch takes no edition-directory or table argument (nor does reread)."""
    assert _options("batch") == {
        "-h", "--help", "--year", "--map", "--pages-dir", "--table-pages",
        "--edition-tsv", "--out", "--per-batch",
    }  # fmt: skip
    assert _options("reread") == {
        "-h", "--help", "--year", "--cells", "--images", "--out"
    }  # fmt: skip


def test_batch_refuses_a_missing_page_image(tmp_path: Path) -> None:
    with pytest.raises(tool.InputError, match="render it first"):
        _batch(tmp_path, "Iowa\t20\n", [21])


def test_batches_hold_about_nine_states_and_only_their_pages(tmp_path: Path) -> None:
    text = "".join(f"{s}\t{i + 2}\n" for i, s in enumerate(STATES))
    assert _batch(tmp_path, text, [i + 2 for i in range(len(STATES))] + [73, 74]) == 0
    out = tmp_path / "out"
    assert sorted(p.name for p in out.iterdir()) == [
        "batch-01", "batch-02", "batch-03", "readers"
    ]  # fmt: skip
    assert list((out / "readers").iterdir()) == []
    sizes = []
    for k in (1, 2, 3):
        bdir = out / f"batch-{k:02d}"
        manifest = json.loads((bdir / "manifest.json").read_text())
        sizes.append(len(manifest["states"]))
        pages = [p for s in manifest["states"] for p in s["pages"]]
        expected = {
            tool.page_image_name(1980, p, suffix)
            for p in pages
            for suffix in ("", "-top", "-bottom")
        }
        assert {f.name for f in (bdir / "pages").iterdir()} == expected
        assert set(manifest["images"]) == expected
        prompt = (bdir / "prompt.md").read_text()
        assert str(tmp_path / "pages") not in prompt
        assert str(bdir / "pages") in prompt
        assert manifest["reader_file"] == str(out / "readers" / f"batch-{k:02d}.tsv")
        assert manifest["reader_file"] in prompt
        for state in manifest["states"]:
            assert state["state"] in prompt
        others = [
            s for s in STATES if s not in {m["state"] for m in manifest["states"]}
        ]
        assert not any(f"- {s}:" in prompt for s in others)
        assert (
            bdir / "spawn.txt"
        ).read_text() == f"Read {bdir / 'prompt.md'} and follow it.\n"
    assert sizes == [9, 9, 2]


def test_a_batch_prompt_carries_the_reader_header(tmp_path: Path) -> None:
    assert _batch(tmp_path, "Iowa\t20\n", [20]) == 0
    prompt = (tmp_path / "out" / "batch-01" / "prompt.md").read_text()
    assert "\t".join(READER_HEADER) in prompt.splitlines()


def test_the_reader_header_is_matchs(tmp_path: Path) -> None:
    assert tool.READER_HEADER == READER_HEADER


@pytest.mark.parametrize("per_batch", [0, 16])
def test_batch_refuses_a_batch_size_out_of_range(
    tmp_path: Path, per_batch: int
) -> None:
    with pytest.raises(tool.InputError):
        _batch(tmp_path, "Iowa\t20\n", [20], per_batch=per_batch)


@pytest.mark.parametrize("year", [1976, 1980])
def test_the_edition_tsv_table_pages_match_the_package(year: int) -> None:
    path = edition_dir(year) / "edition.tsv"
    first, last = read_transcription(edition_dir(year)).edition.table_pages
    assert tool.read_table_pages_from_edition_tsv(path, year) == list(
        range(first, last + 1)
    )


def test_batch_takes_the_table_pages_from_edition_tsv_and_nothing_else(
    tmp_path: Path,
) -> None:
    src = (edition_dir(1980) / "edition.tsv").read_text(encoding="utf-8")
    edition = tmp_path / "ed" / "edition.tsv"
    edition.parent.mkdir()
    edition.write_text(src, encoding="utf-8")
    with pytest.raises(tool.Refused, match="national-table page"):
        _batch(tmp_path, "Iowa\t73\n", [73], edition_tsv=edition)
    (tmp_path / "ok").mkdir()
    assert _batch(tmp_path / "ok", "Iowa\t20\n", [20], edition_tsv=edition) == 0
    prompt = (tmp_path / "ok" / "out" / "batch-01" / "prompt.md").read_text()
    for line in src.splitlines()[1:]:
        key, _, value = line.partition("\t")
        if len(value) > 20:  # the citation, titles, headings, the denominator wording
            assert value not in prompt, key


@pytest.mark.parametrize(
    ("name", "text", "match"),
    [
        ("table.tsv", "key\tvalue\nyear\t1980\ntable_pages\t73-74\n", "not an edition"),
        ("edition.tsv", "year\t1980\ntable_pages\t73-74\n", "header"),
        (
            "edition.tsv",
            "key\tvalue\nyear\t1976\ntable_pages\t73-74\n",
            "is not --year",
        ),
        ("edition.tsv", "key\tvalue\nyear\t1980\ntable_pages\t73 to 74\n", "N or N-M"),
        ("edition.tsv", "key\tvalue\nyear\t1980\ntable_pages\t73,74\n", "N or N-M"),
        (
            "edition.tsv",
            "key\tvalue\nyear\t1980\ntable_pages\t73-74\ntable_pages\t1-2\n",
            "given twice",
        ),
        ("edition.tsv", "key\tvalue\nyear\t1980\ntable_pages\t0-0\n", "outside"),
        ("edition.tsv", "key\tvalue\nyear\t1980\ntable_pages\t9000\n", "outside"),
    ],
)
def test_the_edition_tsv_reader_is_strict(
    tmp_path: Path, name: str, text: str, match: str
) -> None:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    with pytest.raises(tool.InputError, match=match):
        tool.read_table_pages_from_edition_tsv(path, 1980)


# --- templates and the table re-reader ---------------------------------------------------


@pytest.mark.parametrize("template", ["SECTION_TEMPLATE", "TABLE_TEMPLATE"])
def test_the_prompt_templates_carry_no_figure(template: str) -> None:
    text = getattr(tool, template).read_text(encoding="utf-8")
    assert tool.template_problems(text) == []
    assert "{{" in text


@pytest.mark.parametrize("planted", ["389", "1,081,439", "１２", "٣"])
@pytest.mark.parametrize("template", ["SECTION_TEMPLATE", "TABLE_TEMPLATE"])
def test_a_planted_figure_in_a_template_is_caught(template: str, planted: str) -> None:
    """Twin of the test above, ASCII, fullwidth and Arabic-Indic digits alike."""
    text = getattr(tool, template).read_text(encoding="utf-8")
    planted_text = text.replace("Accuracy", f"Iowa {planted}. Accuracy", 1)
    assert planted_text != text
    assert tool.template_problems(planted_text)
    with pytest.raises(tool.Refused):
        tool.fill_template(planted_text, {})


def test_a_template_is_filled_exactly() -> None:
    assert tool.fill_template("a {{x}} b", {"x": "y"}) == "a y b"
    with pytest.raises(tool.InputError):
        tool.fill_template("a {{x}} b", {"x": "y", "z": "w"})
    with pytest.raises(tool.InputError):
        tool.fill_template("a {{x}} {{z}}", {"x": "y"})


@pytest.mark.parametrize(
    ("name", "value", "refused"),
    [
        ("pages_dir", "/w/out\nALABAMA DEMOCRATIC IS 636730", True),
        ("pages_dir", "/w/out\r", True),
        ("state", "Iowa\u200b", True),  # a format character
        ("header", "state\tprinting", False),
        ("state", "Iowa\tx", True),  # a tab only the header may hold
        ("states", "- Iowa: p-20.png\n- Ohio: p-40.png", False),
        ("states", "- Iowa: p-20.png\r\n- Ohio", True),
    ],
)
def test_no_placeholder_value_carries_a_control_character(
    name: str, value: str, refused: bool
) -> None:
    template = "x {{" + name + "}} y"
    if refused:
        with pytest.raises(tool.Refused, match="control characters"):
            tool.fill_template(template, {name: value})
    else:
        assert tool.fill_template(template, {name: value}) == f"x {value} y"


def test_an_out_path_with_a_line_break_is_refused(tmp_path: Path) -> None:
    cells = tmp_path / "cells.tsv"
    cells.write_text("Iowa\tDemocratic\n", encoding="utf-8")
    tile = tmp_path / "p-74-t-01.png"
    Image.new("L", (30, 30), 255).save(tile)
    out = tmp_path / "rr\nIOWA IS 619931"
    with pytest.raises(tool.InputError, match="control characters"):
        tool.run(["reread", "--year", "1980", "--cells", str(cells), "--images",
                  str(tile), "--out", str(out)])  # fmt: skip
    assert not out.exists()


@pytest.mark.parametrize("template", ["SECTION_TEMPLATE", "TABLE_TEMPLATE"])
def test_a_planted_template_refuses_the_command_before_any_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, template: str
) -> None:
    """The commands' own template check, not only fill_template's: nothing written."""
    planted = tmp_path / "planted.md"
    text = getattr(tool, template).read_text(encoding="utf-8")
    planted.write_text(text.replace("Accuracy", "Iowa 389. Accuracy", 1))
    monkeypatch.setattr(tool, template, planted)
    if template == "SECTION_TEMPLATE":
        with pytest.raises(tool.Refused, match="template refused"):
            _batch(tmp_path, "Iowa\t20\n", [20])
    else:
        cells = tmp_path / "cells.tsv"
        cells.write_text("Iowa\tDemocratic\n", encoding="utf-8")
        tile = tmp_path / "p-74-t-01.png"
        Image.new("L", (30, 30), 255).save(tile)
        with pytest.raises(tool.Refused, match="template refused"):
            tool.run(["reread", "--year", "1980", "--cells", str(cells), "--images",
                      str(tile), "--out", str(tmp_path / "out")])  # fmt: skip
    assert not (tmp_path / "out").exists()


def test_the_section_template_states_the_note_printing_duty() -> None:
    """D151 (4): the reader records which printing each note is in."""
    text = tool.SECTION_TEMPLATE.read_text(encoding="utf-8")
    assert "which printing it is printed in" in text


@pytest.mark.parametrize(
    "text",
    [
        "Iowa\n",
        "Iowa\tDemocratic\textra\n",
        "Iowa\tColumn 4\n",
        "Iowa 2\tDemocratic\n",
        "",
    ],
)
def test_the_cell_file_is_strict(tmp_path: Path, text: str) -> None:
    path = tmp_path / "cells.tsv"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(tool.InputError):
        tool.read_cells(path)


def test_reread_gives_each_reader_only_its_cell(tmp_path: Path) -> None:
    cells = tmp_path / "cells.tsv"
    cells.write_text("Iowa\tDemocratic\nTexas\tWrite-in\n", encoding="utf-8")
    tiles = []
    for page, k in ((73, 1), (74, 1)):  # two pages' first tiles: distinct names
        d = tmp_path / f"tiles-{page}"
        d.mkdir()
        t = d / f"p-{page}-t-{k:02d}.png"
        Image.new("L", (30, 30), 255).save(t)
        tiles.append(str(t))
    out = tmp_path / "out"
    assert tool.run(["reread", "--year", "1980", "--cells", str(cells), "--images",
                     *tiles, "--out", str(out)]) == 0  # fmt: skip
    one = (out / "cell-01" / "prompt.md").read_text()
    two = (out / "cell-02" / "prompt.md").read_text()
    assert "Iowa" in one and "Democratic" in one
    assert "Texas" not in one and "Write-in" not in one
    assert "Texas" in two and "Iowa" not in two
    assert {f.name for f in (out / "cell-01" / "pages").iterdir()} == {
        "p-73-t-01.png", "p-74-t-01.png"
    }  # fmt: skip
    assert str(tmp_path / "tiles-73") not in one
    assert (out / "cell-01" / "spawn.txt").read_text().startswith("Read ")


def _reread(tmp_path: Path, cells_text: str, names: list[str]) -> int:
    cells = tmp_path / "cells.tsv"
    cells.write_text(cells_text, encoding="utf-8")
    images = []
    for i, name in enumerate(names):
        d = tmp_path / f"t{i}"
        d.mkdir()
        Image.new("L", (30, 30), 255).save(d / name)
        images.append(str(d / name))
    code: int = tool.run(["reread", "--year", "1980", "--cells", str(cells),
                          "--images", *images, "--out", str(tmp_path / "out")])  # fmt: skip
    return code


@pytest.mark.parametrize(
    ("names", "match"),
    [
        (["p-74-t-01.png", "p-74-t-01.png"], "twice"),  # two copies would overwrite
        (["t-01.png"], "p-NN-t-KK"),
        (["Alabama-636730.png"], "p-NN-t-KK"),  # a figure in a file name
    ],
)
def test_reread_takes_only_distinct_tile_names(
    tmp_path: Path, names: list[str], match: str
) -> None:
    with pytest.raises(tool.InputError, match=match):
        _reread(tmp_path, "Iowa\tDemocratic\n", names)
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("cells_text", ["Iowa\tColumn 4\n", "Iowa\tDemocratic\t1\n"])
def test_reread_reads_the_cell_file_strictly(tmp_path: Path, cells_text: str) -> None:
    with pytest.raises(tool.InputError, match="cell file"):
        _reread(tmp_path, cells_text, ["p-74-t-01.png"])
    assert not (tmp_path / "out").exists()


def _agent() -> tuple[dict[str, str], str]:
    text = (REPO / ".claude" / "agents" / "clerk-scan-reader.md").read_text()
    _, front, body = text.split("---", 2)
    fields = {
        k.strip(): v.strip()
        for k, _, v in (line.partition(":") for line in front.strip().splitlines())
    }
    return fields, body


def test_the_reader_agent_may_only_read_and_write() -> None:
    fields, _ = _agent()
    assert [t.strip() for t in fields["tools"].split(",")] == ["Read", "Write"]


def test_the_reader_agent_pins_its_model() -> None:
    """The tile caps assume the reader's model (owner ruling on #819 round 1)."""
    fields, _ = _agent()
    assert fields["model"] == "claude-sonnet-5-5"


def test_the_reader_agent_instructions_carry_no_figure() -> None:
    """The agent's instructions reach every reader, so they too hold no digit."""
    _, body = _agent()
    assert tool.template_problems(body) == []


def test_the_comma_tail_cue_reads_the_generated_page_upright(
    table: Image.Image,
) -> None:
    cues = tool.upright_cues(tool.ink(table))
    assert cues.score > tool.MIN_UPRIGHT_SCORE
    assert cues.tail_weight >= tool.MIN_TAIL_WEIGHT and cues.tail > 0
    flipped = tool.upright_cues(tool.ink(table.rotate(180)))
    assert flipped.score < 0 and flipped.tail < 0


@pytest.mark.parametrize(
    ("tail", "tail_weight", "refused"),
    [(-0.94, 4847.0, True), (-0.31, 2066.0, False), (-0.94, 999.0, False)],
)
def test_contradicting_comma_tails_refuse_a_page(
    table: Image.Image,
    monkeypatch: pytest.MonkeyPatch,
    tail: float,
    tail_weight: float,
    refused: bool,
) -> None:
    """The figures' cue may only refuse: with the evidence, contradicting by > 0.5.

    The first case is 1980 p. 52's pair of scores (upside down, ascender cue +0.39),
    with its ascender evidence (1,198) raised over the floor the page now fails anyway.
    """
    monkeypatch.setattr(
        tool,
        "upright_cues",
        lambda a: tool.UprightCues(0.39, 2500.0, tail, tail_weight),
    )
    if refused:
        with pytest.raises(tool.Refused, match="cues disagree"):
            tool.set_upright(table, None)
    else:
        _, how = tool.set_upright(table, None)
        assert how.quarter_turns == 0 and how.tail_score == tail


def test_max_skew_widens_the_search(table: Image.Image) -> None:
    planted = table.rotate(
        2.0, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=255
    )
    with pytest.raises(tool.Refused, match="--max-skew"):
        tool.set_upright(planted, None)
    _, how = tool.set_upright(planted, None, max_skew=3.0)
    assert how.quarter_turns == 0
    assert how.skew == pytest.approx(-2.0, abs=0.05)


@pytest.mark.parametrize("max_skew", ["0", "-1", "5.5"])
def test_max_skew_is_bounded(tmp_path: Path, pinned_pdf: Path, max_skew: str) -> None:
    with pytest.raises(tool.InputError, match="--max-skew"):
        tool.run(
            ["render", "--year", "1980", "--pdf", str(pinned_pdf), "--pages", "74",
             "--out", str(tmp_path / "out"), "--max-skew", max_skew],
            rasterize=_never,
        )  # fmt: skip


# --- pad ---------------------------------------------------------------------------------

_HEAD = "\t".join(READER_HEADER)


def test_pad_restores_only_trailing_blank_fields() -> None:
    text = (
        f"{_HEAD}\n"
        "Iowa\tcandidate_list\t20\tDemocratic\t619931\n"  # unclear's tab lost
        "Iowa\trecapitulation\t21\tScattering\n"  # figure's and unclear's lost
        "Iowa\trecapitulation\t21\tOther\t7476\tfourth digit six or eight\n"
        "Iowa\tfootnote\t21\t4\t\tIncludes 4,298 votes for Socialist Party.\n"
    )
    padded, count = tool.pad_reader_file(text)
    assert count == 2
    rows = [line.split("\t") for line in padded.splitlines()]
    assert all(len(r) == len(READER_HEADER) for r in rows)
    assert rows[1] == ["Iowa", "candidate_list", "20", "Democratic", "619931", ""]
    assert rows[2] == ["Iowa", "recapitulation", "21", "Scattering", "", ""]
    assert padded.splitlines()[3:] == text.splitlines()[3:]


@pytest.mark.parametrize(
    "body",
    [
        "Iowa\tcandidate_list\t20\n",  # no label
        "Iowa\tcandidate_list\t20\tDemocratic\t1\t\textra\n",  # seven fields
        "\n",  # a blank line
    ],
)
def test_pad_refuses_a_row_it_cannot_restore(body: str) -> None:
    with pytest.raises(tool.InputError):
        tool.pad_reader_file(f"{_HEAD}\n{body}")


def test_pad_refuses_a_file_without_the_header() -> None:
    with pytest.raises(tool.InputError, match="header"):
        tool.pad_reader_file("state\tprinting\nIowa\tx\n")


def test_pad_writes_a_padded_copy_that_match_reads(tmp_path: Path) -> None:
    from usvote.clerk.match import read_reader_files

    readers = tmp_path / "readers"
    readers.mkdir()
    (readers / "batch-01.tsv").write_text(
        f"{_HEAD}\nIowa\tcandidate_list\t20\tDemocratic\t619931\n", encoding="utf-8"
    )
    out = tmp_path / "padded"
    assert tool.run(["pad", "--readers", str(readers), "--out", str(out)]) == 0
    assert (readers / "batch-01.tsv").read_text().endswith("619931\n")  # untouched
    _, problems = read_reader_files(
        [out / "r1-batch-01.tsv"], states=["Iowa"], pages=62
    )
    assert problems == []
    _, before = read_reader_files([readers / "batch-01.tsv"], states=["Iowa"], pages=62)
    assert before  # the unpadded file is refused, which is why pad exists


def _readers(root: Path, name: str, files: dict[str, str]) -> Path:
    d = root / name
    d.mkdir()
    for fname, body in files.items():
        (d / fname).write_text(f"{_HEAD}\n{body}", encoding="utf-8")
    return d


def test_pad_lets_a_later_read_replace_a_state(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A re-read is a fresh batch run; pad keeps the latest read of each state."""
    first = _readers(tmp_path, "first", {
        "batch-01.tsv": "Iowa\tcandidate_list\t20\tDemocratic\t619931\n"
                        "Ohio\tcandidate_list\t40\tDemocratic\t2011621\n",
    })  # fmt: skip
    again = _readers(tmp_path, "again", {
        "batch-01.tsv": "Ohio\tcandidate_list\t40\tDemocratic\t2011621\tthird digit\n",
    })  # fmt: skip
    third = _readers(tmp_path, "third", {
        "batch-01.tsv": "Iowa\tcandidate_list\t20\tDemocratic\t619981\n",
    })  # fmt: skip
    out = tmp_path / "padded"
    argv = ["pad", "--readers", str(first), "--readers", str(again),
            "--readers", str(third), "--out", str(out)]  # fmt: skip
    assert tool.run(argv) == 0
    assert sorted(f.name for f in out.iterdir()) == [
        "r2-batch-01.tsv", "r3-batch-01.tsv"
    ]  # fmt: skip
    assert "Ohio" in (out / "r2-batch-01.tsv").read_text()
    assert "619981" in (out / "r3-batch-01.tsv").read_text()
    printed = capsys.readouterr().out
    assert "Ohio: read again in --readers #2; reads the same" in printed
    assert "Iowa: read again in --readers #3; READS DIFFERENTLY" in printed
    assert "r1-batch-01.tsv: every state read again later" in printed
    for d in (first, again, third):  # the readers' files are never changed
        assert (d / "batch-01.tsv").read_text().startswith(_HEAD)


def test_pad_refuses_a_state_in_two_files_of_one_directory(tmp_path: Path) -> None:
    d = _readers(tmp_path, "r", {
        "batch-01.tsv": "Iowa\tcandidate_list\t20\tDemocratic\t619931\n",
        "batch-02.tsv": "Iowa\tcandidate_list\t20\tDemocratic\t619931\n",
    })  # fmt: skip
    with pytest.raises(tool.InputError, match="two files"):
        tool.run(["pad", "--readers", str(d), "--out", str(tmp_path / "out")])
    assert not (tmp_path / "out").exists()


# --- render into an existing output ----------------------------------------------------


def _render(
    out: Path, pdf: Path, pages: str, image: Image.Image, rotate: int | None = None
) -> int:
    code: int = tool.cmd_render(1980, pdf, pages, out, rotate, _raster(image))
    return code


def test_render_adds_a_refused_page_to_its_output(
    tmp_path: Path, pinned_pdf: Path, table: Image.Image
) -> None:
    digits, _ = table_page(labels=False)
    out = tmp_path / "pages"
    assert _render(out, pinned_pdf, "73", table) == 0
    assert _render(out, pinned_pdf, "74", digits) == 1  # refused: figures alone
    record = json.loads((out / "render.json").read_text())
    assert [r["page"] for r in record["refused"]] == [74]
    assert _render(out, pinned_pdf, "74", digits, rotate=0) == 0
    record = json.loads((out / "render.json").read_text())
    assert [p["page"] for p in record["pages"]] == [73, 74]
    assert record["refused"] == []
    assert record["pages"][1]["rotate_given"] is True
    assert sorted(f.name for f in out.iterdir()) == [
        "p-73.png",
        "p-74.png",
        "render.json",
    ]


def test_render_refuses_a_page_its_output_already_holds(
    tmp_path: Path, pinned_pdf: Path, table: Image.Image
) -> None:
    out = tmp_path / "pages"
    assert _render(out, pinned_pdf, "73", table) == 0
    before = (out / "render.json").read_text()
    with pytest.raises(tool.Refused, match="already holds"):
        tool.cmd_render(1980, pinned_pdf, "73-74", out, None, _never)
    assert (out / "render.json").read_text() == before


def test_render_refuses_another_editions_output(
    tmp_path: Path, pinned_pdf: Path, table: Image.Image
) -> None:
    out = tmp_path / "pages"
    assert _render(out, pinned_pdf, "73", table) == 0
    record = json.loads((out / "render.json").read_text())
    record["sha256"] = "0" * 64
    (out / "render.json").write_text(json.dumps(record))
    with pytest.raises(tool.InputError, match="not this edition"):
        tool.cmd_render(1980, pinned_pdf, "74", out, None, _never)


def test_render_refuses_an_output_holding_other_files(
    tmp_path: Path, pinned_pdf: Path, table: Image.Image
) -> None:
    out = tmp_path / "pages"
    assert _render(out, pinned_pdf, "73", table) == 0
    (out / "notes.txt").write_text("x")
    with pytest.raises(tool.InputError, match="did not write"):
        tool.cmd_render(1980, pinned_pdf, "74", out, None, _never)


# --- the pin and the exit codes --------------------------------------------------------


def test_the_sha256_covers_every_byte_of_a_large_file(tmp_path: Path) -> None:
    big = tmp_path / "big.pdf"
    data = bytes(range(256)) * (3 * 4096 + 7)  # a little over 3 MiB
    big.write_bytes(data)
    assert tool.sha256_of(big) == hashlib.sha256(data).hexdigest()
    big.write_bytes(data[:-1] + b"x")  # differs only in its last byte
    assert tool.sha256_of(big) != hashlib.sha256(data).hexdigest()


def test_a_pdf_pinned_for_one_year_is_refused_for_another(
    tmp_path: Path, pinned_pdf: Path
) -> None:
    with pytest.raises(tool.Refused, match="not the catalog's pin for 1976"):
        tool.cmd_render(1976, pinned_pdf, "56", tmp_path / "out", None, _never)


def _main(argv: list[str]) -> int:
    code: int = tool.main(argv)
    return code


def test_unreadable_inputs_exit_two_not_one(tmp_path: Path) -> None:
    """Exit 1 means a guard refused; a file that cannot be read is an input error."""
    missing = tmp_path / "missing.tsv"
    pages = _pages_dir(tmp_path, [20])
    batch = ["batch", "--year", "1980", "--pages-dir", str(pages),
             "--table-pages", "73-74"]  # fmt: skip
    assert _main([*batch, "--map", str(missing), "--out", str(tmp_path / "o1")]) == 2
    latin = tmp_path / "latin.tsv"
    latin.write_bytes(b"Iowa\t20\n\xe9\n")
    assert _main([*batch, "--map", str(latin), "--out", str(tmp_path / "o2")]) == 2
    corrupt = tmp_path / "p-74.png"
    corrupt.write_bytes(b"not a png")
    tile = ["tile", "--image", str(corrupt), "--label", "0:10", "--header", "0:10",
            "--body", "10:30", "--figures", "10:40"]  # fmt: skip
    assert _main([*tile, "--out", str(tmp_path / "o3")]) == 2
    Image.new("L", (60, 60), 255).save(corrupt)
    assert _main([*tile, "--out", str(tmp_path / "o4"), "--max-tokens", "-5"]) == 2


# --- round 2: the comma lane, tile names, paths as given, pdftoppm ---------------------


def _figures_page(size: int, gutter: int) -> tuple[Image.Image, int, int]:
    """Right-aligned comma-grouped figures in three columns ``gutter`` px apart, so
    every row's thousands commas line up in one lane. Returns the image and the span
    of the figure columns."""
    font = _font(size)
    image = Image.new("L", (1800, 900), 255)
    draw = ImageDraw.Draw(image)
    rnd = random.Random(11)
    width = int(draw.textlength("8,888,888", font=font))
    x0 = 100
    for row in range(14):
        for col in range(3):
            text = f"{rnd.randint(1_000_000, 9_999_999):,}"
            right = x0 + col * (width + gutter) + width
            draw.text((right - draw.textlength(text, font=font), 60 + row * 55), text,
                      font=font, fill=0)  # fmt: skip
    return image, x0, x0 + 3 * width + 2 * gutter


@pytest.mark.parametrize("size", [34, 46])
def test_a_comma_lane_is_never_taken_for_a_gutter(size: int) -> None:
    """Figures packed with gutters narrower than a digit is tall: no cut (round 2, N1)."""
    image, x0, x1 = _figures_page(size, gutter=8)
    runs = tool.tallest_dark_run_per_column(image, [(40, 880)])
    height = tool.digit_height(runs, x0, x1)
    assert height > tool.MAX_DOT_RUN
    with pytest.raises(tool.Refused, match="no blank column"):
        tool.split_bands(runs, x0, x1, (x1 - x0) // 2, max(tool.MIN_BLANK_RUN, height))


@pytest.mark.parametrize("size", [34, 46])
def test_a_gutter_wider_than_a_digit_is_cut_in(size: int) -> None:
    image, x0, x1 = _figures_page(size, gutter=70)
    runs = tool.tallest_dark_run_per_column(image, [(40, 880)])
    height = tool.digit_height(runs, x0, x1)
    bands = tool.split_bands(
        runs, x0, x1, (x1 - x0) // 2 + 40, max(tool.MIN_BLANK_RUN, height)
    )
    assert len(bands) > 1
    for cut in (b[0] for b in bands[1:]):
        assert runs[cut] <= tool.MAX_DOT_RUN
        assert all(runs[c] <= tool.MAX_DOT_RUN for c in range(cut - 5, cut + 6))


def test_tile_records_the_digit_height_it_cut_by(tmp_path: Path) -> None:
    image, _ = table_page()
    _, record = _tile(tmp_path, image, max_side=1000, max_tokens=1000)
    height, min_blank = record["digit_height"], record["min_blank_run"]
    assert isinstance(height, int) and height > tool.MAX_DOT_RUN
    assert min_blank == max(tool.MIN_BLANK_RUN, height)


def test_a_span_with_no_figure_stroke_cannot_be_measured() -> None:
    import numpy as np

    with pytest.raises(tool.Refused, match="no figure stroke"):
        tool.digit_height(np.full(100, 3), 0, 100)


@pytest.mark.parametrize(
    "name",
    [
        "p-619931-t-01.png",  # a figure as a page number (round 2, N2)
        "p-80-t-01.png",  # past 1980's 79 pages
        "p-74-t-123.png",  # a three-digit tile number
        "p-074-t-01.png",  # not as tile pads it
        "p-74-t-1.png",
    ],
)
def test_reread_takes_only_tile_names_of_the_edition(tmp_path: Path, name: str) -> None:
    with pytest.raises(tool.InputError, match="tile"):
        _reread(tmp_path, "Iowa\tDemocratic\n", [name])
    assert not (tmp_path / "out").exists()


def test_a_symlinked_out_whose_name_breaks_a_line_writes_nothing(
    tmp_path: Path,
) -> None:
    """The path as given reaches prompts, not only the path it resolves to (N6)."""
    target = tmp_path / "real"
    target.mkdir()  # an existing, empty directory the link points at
    link = tmp_path / "rr\nIOWA IS 619931"
    link.symlink_to(target, target_is_directory=True)
    cells = tmp_path / "cells.tsv"
    cells.write_text("Iowa\tDemocratic\n", encoding="utf-8")
    tile = tmp_path / "p-74-t-01.png"
    Image.new("L", (30, 30), 255).save(tile)
    with pytest.raises(tool.InputError, match="control characters"):
        tool.run(["reread", "--year", "1980", "--cells", str(cells), "--images",
                  str(tile), "--out", str(link)])  # fmt: skip
    assert list(target.iterdir()) == []  # refused before anything was written


class _FakeRun:
    """Stands in for subprocess.run: records argv and writes the .pgm pdftoppm would."""

    def __init__(self, returncode: int = 0) -> None:
        self.argv: list[str] = []
        self.returncode = returncode

    def __call__(
        self, argv: list[str], **_: object
    ) -> subprocess.CompletedProcess[bytes]:
        self.argv = argv
        if self.returncode == 0:
            Image.new("L", (20, 20), 255).save(Path(argv[-1]).with_suffix(".pgm"))
        return subprocess.CompletedProcess(argv, self.returncode, b"", b"bad page")


def test_pdftoppm_reads_an_absolute_pdf_and_writes_under_its_workdir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = _FakeRun()
    monkeypatch.setattr(tool.shutil, "which", lambda name: "/usr/bin/pdftoppm")
    monkeypatch.setattr(tool.subprocess, "run", fake)
    work = tmp_path / "out"
    work.mkdir()
    monkeypatch.chdir(tmp_path)
    (tmp_path / "-mono.pdf").write_bytes(b"%PDF")
    image = tool.pdftoppm(Path("-mono.pdf"), 74, 300, work)
    assert image.size == (20, 20)
    pdf_arg, prefix = fake.argv[-2], Path(fake.argv[-1])
    assert pdf_arg == str((tmp_path / "-mono.pdf").resolve())  # never read as an option
    assert work.resolve() in prefix.resolve().parents  # scratch under --out, not /tmp
    assert list(work.iterdir()) == []  # and removed afterwards


def test_pdftoppm_failing_is_an_input_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tool.shutil, "which", lambda name: "/usr/bin/pdftoppm")
    monkeypatch.setattr(tool.subprocess, "run", _FakeRun(returncode=1))
    with pytest.raises(tool.InputError, match="pdftoppm failed on p. 74"):
        tool.pdftoppm(tmp_path / "x.pdf", 74, 300, tmp_path)


def test_a_missing_pdftoppm_is_an_input_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tool.shutil, "which", lambda name: None)
    with pytest.raises(tool.InputError, match="not installed"):
        tool.pdftoppm(tmp_path / "x.pdf", 74, 300, tmp_path)


def test_tile_cuts_by_the_digit_height_it_measures(tmp_path: Path) -> None:
    """cmd_tile itself, not only split_bands: 46 px comma figures with 8 px gutters and a
    cap that needs a cut leave nowhere a digit-height gutter fits, so it refuses (at the
    12 px floor alone it would cut, at x = 565)."""
    image, x0, x1 = _figures_page(46, gutter=8)
    src = tmp_path / "p-74.png"
    image.save(src)
    with pytest.raises(tool.Refused, match="no blank column"):
        tool.cmd_tile(src, (0, 90), (0, 40), (40, 330), (x0, x1), tmp_path / "t",
                      400, tool.MAX_TOKENS)  # fmt: skip
    assert not (tmp_path / "t").exists()


def test_pad_sets_a_doubt_aside_but_not_a_different_figure(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The same figure without the doubt reads the same; a different one does not."""
    first = _readers(tmp_path, "first", {
        "batch-01.tsv": "Iowa\tcandidate_list\t20\tDemocratic\t123456\tthird digit three or eight\n"
                        "Ohio\tcandidate_list\t40\tDemocratic\t123456\tthird digit three or eight\n",
    })  # fmt: skip
    again = _readers(tmp_path, "again", {
        "batch-01.tsv": "Iowa\tcandidate_list\t20\tDemocratic\t123456\n"
                        "Ohio\tcandidate_list\t40\tDemocratic\t128456\n",
    })  # fmt: skip
    argv = ["pad", "--readers", str(first), "--readers", str(again),
            "--out", str(tmp_path / "padded")]  # fmt: skip
    assert tool.run(argv) == 0
    printed = capsys.readouterr().out
    assert "Iowa: read again in --readers #2; reads the same" in printed
    assert "Ohio: read again in --readers #2; READS DIFFERENTLY" in printed


# --- the acceptance gate's survivors ---------------------------------------------------


@pytest.mark.parametrize(
    ("later", "why"),
    [
        (
            "Iowa\tfootnote\t21\t4\t\tIncludes 749 votes for Communist Party.\n",
            "a note's text changed",
        ),
        (
            "Iowa\tcandidate_list\t20\tDemocratic\t619931\t\n" * 2,
            "a line read twice",
        ),
    ],
)
def test_pad_reads_a_changed_note_or_a_repeated_line_differently(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], later: str, why: str
) -> None:
    first_body = "Iowa\tcandidate_list\t20\tDemocratic\t619931\t\n"
    if "footnote" in later:
        first_body += (
            "Iowa\tfootnote\t21\t4\t\tIncludes 738 votes for Communist Party.\n"
        )
        later = "Iowa\tcandidate_list\t20\tDemocratic\t619931\t\n" + later
    first = _readers(tmp_path, "first", {"batch-01.tsv": first_body})
    again = _readers(tmp_path, "again", {"batch-01.tsv": later})
    argv = ["pad", "--readers", str(first), "--readers", str(again),
            "--out", str(tmp_path / "padded")]  # fmt: skip
    assert tool.run(argv) == 0
    assert "Iowa: read again in --readers #2; READS DIFFERENTLY" in (
        capsys.readouterr().out
    ), why


def test_pdftoppm_refuses_a_workdir_in_a_checkout_before_running(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clone = tmp_path / "clone"
    (clone / ".git").mkdir(parents=True)
    fake = _FakeRun()
    monkeypatch.setattr(tool.shutil, "which", lambda name: "/usr/bin/pdftoppm")
    monkeypatch.setattr(tool.subprocess, "run", fake)
    with pytest.raises(tool.Refused, match="lies in the git checkout"):
        tool.pdftoppm(tmp_path / "x.pdf", 1, 300, clone / "out")
    assert fake.argv == []  # pdftoppm never ran


def test_a_page_whose_turn_is_unclear_is_refused(
    table: Image.Image, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The turn gate itself, apart from the later upright and skew gates."""
    monkeypatch.setattr(tool, "turn_class", lambda image, limit: (0, 1.2))
    with pytest.raises(tool.Refused, match="across or down"):
        tool.set_upright(table, None)
