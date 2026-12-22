"""Tests for ``scripts/clerk_scan_read.py``, the scanned-edition reading aid (#819).

The script is loaded by path, as ``clerk_crosscheck.py`` is. Every image is generated
here with Pillow (its bundled FreeType font draws real glyphs); no Clerk page, no PDF
and no system binary is used.
"""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import random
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
    width: int = 1700, height: int = 1100, *, labels: bool = True, rows: int = 14
) -> tuple[Image.Image, list[tuple[int, int]]]:
    """An invented national-table page, and the x-spans of every figure drawn.

    Title-case state labels with dot leaders, six comma-grouped figure columns with
    gutters, and column headings; ``labels=False`` draws the figures alone.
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


def test_a_symlinked_file_into_the_repo_is_not_written(tmp_path: Path) -> None:
    target = REPO / "scan-file-never-created.txt"
    link = tmp_path / "p-07.png"
    link.symlink_to(target)
    with pytest.raises(tool.Refused):
        tool._write_text(link, "x")
    assert not target.exists()


def _pdf(tmp_path: Path) -> Path:
    pdf = tmp_path / "edition.pdf"
    pdf.write_bytes(b"%PDF-1.4 invented bytes\n")
    return pdf


def _never(*_: object) -> Image.Image:
    raise AssertionError("rasterized a page")


@pytest.mark.parametrize("command", ["render", "tile", "batch", "reread", "pad"])
def test_every_subcommand_refuses_an_output_in_a_checkout(
    tmp_path: Path, command: str
) -> None:
    checkout = tmp_path / "clone"
    (checkout / ".git").mkdir(parents=True)
    out = checkout / "out"
    image = tmp_path / "p.png"
    Image.new("L", (40, 40), 255).save(image)
    cells = tmp_path / "cells.tsv"
    cells.write_text("Iowa\tDemocratic\n")
    state_map = tmp_path / "map.tsv"
    state_map.write_text("Iowa\t20\n")
    readers = tmp_path / "readers"
    readers.mkdir()
    (readers / "batch-01.tsv").write_text("\t".join(READER_HEADER) + "\n")
    argv = {
        "render": ["render", "--year", "1980", "--pdf", str(_pdf(tmp_path)),
                   "--pages", "74", "--out", str(out)],
        "tile": ["tile", "--image", str(image), "--label", "0:10", "--header", "0:10",
                 "--body", "10:30", "--figures", "10:40", "--out", str(out)],
        "batch": ["batch", "--year", "1980", "--map", str(state_map), "--pages-dir",
                  str(tmp_path), "--table-pages", "73-74", "--out", str(out)],
        "reread": ["reread", "--year", "1980", "--cells", str(cells), "--images",
                   str(image), "--out", str(out)],
        "pad": ["pad", "--readers", str(readers), "--out", str(out)],
    }[command]  # fmt: skip
    with pytest.raises(tool.Refused):
        tool.run(argv, rasterize=_never)
    assert not out.exists()


def test_batch_refuses_a_pages_dir_in_a_checkout(tmp_path: Path) -> None:
    checkout = tmp_path / "clone"
    (checkout / ".git").mkdir(parents=True)
    state_map = tmp_path / "map.tsv"
    state_map.write_text("Iowa\t20\n")
    with pytest.raises(tool.Refused):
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

    def spy(pdf: Path, page: int, dpi: int) -> Image.Image:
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
    """An invented PDF, and a catalog edition pinned to its bytes."""
    pdf = _pdf(tmp_path)
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    pinned = EDITIONS_BY_YEAR[1980]._replace(sha256=digest)
    monkeypatch.setattr(tool, "edition_for", lambda year: pinned)
    return pdf


def _raster(image: Image.Image) -> Callable[[Path, int, int], Image.Image]:
    return lambda pdf, page, dpi: image.copy()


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
    assert (out / "p-74.png").is_file()
    assert record["refused"] == []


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
    _, how = tool.set_upright(planted, None)
    assert (turn + how.quarter_turns) % 4 == 0  # exact
    assert how.skew == pytest.approx(-skew, abs=0.05)  # the plan's tolerance


def test_a_page_of_figures_alone_is_not_set_upright_unaided() -> None:
    digits, _ = table_page(labels=False)
    with pytest.raises(tool.Refused, match="upright from upside down"):
        tool.set_upright(digits, None)


@pytest.mark.parametrize("skew", [-2.5, 1.6, 2.0, 2.5])
def test_a_skew_beyond_the_search_is_refused(table: Image.Image, skew: float) -> None:
    """Including a skew whose half-size search peaks inside the range (2.0, 2.5)."""
    planted = table.rotate(
        skew, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=255
    )
    with pytest.raises(tool.Refused, match="edge"):
        tool.measure_skew(planted)


# --- tile -----------------------------------------------------------------------------


def _tile(
    tmp_path: Path, image: Image.Image, **caps: int
) -> tuple[Path, dict[str, object]]:
    src = tmp_path / "p-74.png"
    image.save(src)
    out = tmp_path / "tiles"
    code = tool.cmd_tile(
        src, (40, 600), (140, 200), (220, 960), (600, 1700), out,
        caps.get("max_side", tool.MAX_SIDE), caps.get("max_tokens", tool.MAX_TOKENS),
    )  # fmt: skip
    assert code == 0
    return out, json.loads((out / "tiles.json").read_text())


def test_tiles_cover_every_band_and_carry_the_strip(tmp_path: Path) -> None:
    image, spans = table_page()
    out, record = _tile(tmp_path, image, max_side=1000, max_tokens=1000)
    tiles = record["tiles"]
    assert isinstance(tiles, list) and len(tiles) > 1
    bands = [tuple(t["band"]) for t in tiles]
    assert bands[0][0] == 600 and bands[-1][1] == 1700
    assert all(a[1] == b[0] for a, b in zip(bands, bands[1:], strict=False))
    for cut in (b[0] for b in bands[1:]):
        assert not any(x0 < cut < x1 for x0, x1 in spans), (
            f"cut at {cut} splits a figure"
        )
    label_head = image.crop((40, 140, 600, 200)).tobytes()
    label_body = image.crop((40, 220, 600, 960)).tobytes()
    for t in tiles:
        with Image.open(out / t["file"]) as im:
            assert im.crop((0, 0, 560, 60)).tobytes() == label_head
            assert im.crop((0, 70, 560, 810)).tobytes() == label_body
            scale = tool.tile_scale(im.width, im.height, 1000, 1000)
        assert tool.DPI * scale >= tool.TARGET_DPI
        assert t["effective_dpi"] >= tool.TARGET_DPI


def test_one_tile_when_the_band_fits(tmp_path: Path) -> None:
    image, _ = table_page()
    _, record = _tile(tmp_path, image)
    tiles = record["tiles"]
    assert isinstance(tiles, list) and [t["band"] for t in tiles] == [[600, 1700]]


def test_an_over_tall_tile_is_refused(tmp_path: Path) -> None:
    image, _ = table_page()
    with pytest.raises(tool.Refused, match="cannot read"):
        _tile(tmp_path, image, max_side=400, max_tokens=200)
    assert not (tmp_path / "tiles").exists()


def test_a_band_with_no_blank_column_is_refused() -> None:
    import numpy as np

    with pytest.raises(tool.Refused, match="no blank column"):
        tool.split_bands(np.ones(500), 0, 500, 100)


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


def test_batch_refuses_a_national_table_page(tmp_path: Path) -> None:
    with pytest.raises(tool.Refused, match="(?i)stop for the owner"):
        _batch(tmp_path, "Iowa\t20\nTexas\t72,73\n", [20, 72, 73])
    assert not (tmp_path / "out").exists()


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
        assert not any(name.startswith(("p-73", "p-74")) for name in expected)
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
    for k in (1, 2):
        t = tmp_path / f"t-{k:02d}.png"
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
        "t-01.png", "t-02.png"
    }  # fmt: skip
    assert str(tmp_path / "t-01.png") not in one
    assert (out / "cell-01" / "spawn.txt").read_text().startswith("Read ")


def test_the_reader_agent_may_only_read_and_write() -> None:
    text = (REPO / ".claude" / "agents" / "clerk-scan-reader.md").read_text()
    front = text.split("---")[1]
    tools_line = next(line for line in front.splitlines() if line.startswith("tools:"))
    assert [t.strip() for t in tools_line.split(":", 1)[1].split(",")] == [
        "Read",
        "Write",
    ]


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

    The first case is 1980 p. 52's pair of scores (upside down, ascender cue +0.39).
    """
    monkeypatch.setattr(
        tool,
        "upright_cues",
        lambda a: tool.UprightCues(0.39, 1198.0, tail, tail_weight),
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
    _, problems = read_reader_files([out / "batch-01.tsv"], states=["Iowa"], pages=62)
    assert problems == []
    _, before = read_reader_files([readers / "batch-01.tsv"], states=["Iowa"], pages=62)
    assert before  # the unpadded file is refused, which is why pad exists
