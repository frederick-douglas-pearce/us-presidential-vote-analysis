"""The source-namespacing layering invariants, as tests rather than conventions (D015).

``CLAUDE.md`` states the rule in both directions: EC is the source-of-truth spine (D006),
so a popular-vote source reading domain facts *from* the spine is expected, while the
reverse must never happen. Two greppable invariants express it:

- **No module under ``usvote/pv/`` names ``dwh.votes`` in code.** The shared PV contracts
  are source-neutral; EC-star-schema knowledge belongs to the top-level EC-domain modules
  (``spine.py``, ``years.py``, ``join.py``, ``snapshot.py``, ``hybrid.py``,
  ``warehouse.py``). A ``dwh.votes`` reference in a ``usvote/pv/`` **query** means EC
  knowledge has leaked into the shared layer.
- **Nothing under a lower subpackage (``_LOWER_SUBPACKAGES``: every source and ``pv``)
  imports a module that sits above it** — the
  ``warehouse.py`` composition root, or ``hybrid.py``. A back-import inverts D015 into a
  cycle.

A third invariant joined them in #140, and it guards a different property — not layering
but **provenance**. ``usvote/pv/absences.py`` classifies pre-1976 popular-vote absences
from public-domain sources so the public snapshot needs no UCSB input (D022/D030), and
``tests/unit/test_ucsb_transform.py::TestRealCorpus`` uses UCSB as the *control* that
validates it. Both properties collapse if the two ever touch, in either direction: a
forward import would make the catalog UCSB-derived after all, and a **back**-import
(anything under ``usvote/ucsb/`` reaching for the catalog) would make the control test
circular — UCSB would be checking a number it had supplied. The back-direction is the one
with teeth, so it is enforced as its own test rather than folded into the sweep above.

**Why this file exists.** Both rules were cited as "the greppable ``dwh.votes`` guard" in
several docstrings (``join.py``, ``warehouse.py``, ``test_api_import_graph.py``) and by the
``warehouse`` back-import test, which says it "mirrors" it. It turned out only the
``warehouse`` half was ever enforced: the ``dwh.votes`` rule was a human-greppable
convention, so nothing failed if it regressed. Found while adding ``usvote/hybrid.py``
(#121), whose structural protection rests on the same rule.

**Code, not prose** — and that distinction is load-bearing rather than a convenience.
Enforcing this over raw file text immediately flagged ``pv/load.py``, whose docstring
explains that ``usvote.spine.read_ec_participation`` has *already* read ``dwh.votes`` by
the time the roster loads. That prose is correct and is exactly the kind of cross-layer
reasoning the docs should record; banning the literal would make the guard punish accurate
documentation. So :func:`code_only` drops docstrings and comments and keeps **every other
string literal** — SQL lives in f-strings, and SQL is precisely where a real violation
would hide.
"""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import pytest

import usvote
from usvote.clerk.config import CLERK_CORPUS_DIR_VAR

PKG_ROOT = Path(usvote.__file__).parent

#: The subpackages that sit *below* the EC-domain top-level modules.
#:
#: **Every source subpackage must be listed here**, or the guards that scan it are
#: silently vacuous for it — this tuple is not derived from the filesystem, so a new
#: subpackage is unguarded until it is named. ``census`` joined in #181, ``clerk`` in
#: #763.
_LOWER_SUBPACKAGES = ("mit", "ucsb", "pv", "census", "clerk")


def code_only(source: str) -> str:
    """Return ``source`` with docstrings and comments removed, other strings intact.

    ``ast.unparse`` drops comments for free; docstrings are blanked node-by-node. What
    survives is the code — including the string literals that carry SQL, which is the thing
    the layering guard actually cares about.
    """
    tree = ast.parse(source)
    holders = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    for node in ast.walk(tree):
        if not isinstance(node, holders) or not node.body:
            continue
        first = node.body[0]
        if (
            isinstance(first, ast.Expr)
            and isinstance(first.value, ast.Constant)
            and isinstance(first.value.value, str)
        ):
            first.value.value = ""
    return ast.unparse(tree)


def _modules_under(*subpackages: str) -> list[Path]:
    return [py for sub in subpackages for py in sorted((PKG_ROOT / sub).rglob("*.py"))]


def imports(source: str, module: str) -> bool:
    """Whether ``source`` imports ``module``, in **any** of the spellings Python allows.

    Naively matching only ``import usvote.hybrid`` / ``from usvote.hybrid`` misses
    ``from usvote import hybrid`` — which is the prevailing style in this repo, including
    inside the very subpackages being guarded (``usvote/mit/__main__.py``,
    ``usvote/ucsb/scrape.py``). A guard blind to the common spelling is worse than none,
    since it reads as enforcement. Parsed rather than grepped, so it also cannot
    false-positive on a docstring that quotes an import line.
    """
    package, _, name = module.rpartition(".")
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            if any(a.name == module or a.name.startswith(f"{module}.") for a in node.names):
                return True
        elif isinstance(node, ast.ImportFrom):
            if node.module == module or (node.module or "").startswith(f"{module}."):
                return True
            if node.module == package and any(a.name == name for a in node.names):
                return True
    return False


# --- the scan mechanism itself ----------------------------------------------


PROSE_AND_SQL = '''
"""A module docstring that mentions dwh.votes for explanatory reasons."""

def f(schema: str) -> str:
    """Another docstring naming dwh.votes."""
    # A comment naming dwh.votes.
    return f"SELECT * FROM {schema}.votes"

def g() -> str:
    return "SELECT * FROM dwh.votes"
'''


def test_the_scan_ignores_prose() -> None:
    """A docstring or comment naming the fact is documentation, not a dependency."""
    stripped = code_only(PROSE_AND_SQL)
    assert "explanatory reasons" not in stripped
    assert "A comment naming" not in stripped


def test_the_scan_still_sees_sql_in_a_string_literal() -> None:
    """The non-vacuity proof: stripping prose must not strip the queries.

    Without this, ``code_only`` could return an empty string and every layering assertion
    below would pass by inspecting nothing.
    """
    stripped = code_only(PROSE_AND_SQL)
    assert "dwh.votes" in stripped  # from g()'s literal
    assert "{schema}.votes" in stripped  # and the f-string survives as an f-string


# --- the invariants ---------------------------------------------------------


@pytest.mark.parametrize("subpackage", ["pv", "census", "clerk"])
def test_no_lower_subpackage_names_the_ec_votes_fact_in_code(subpackage: str) -> None:
    """D006/D015: EC-star-schema knowledge stays out of the shared and source layers.

    ``usvote/spine.py`` exists precisely so a stage can read EC facts across a DI seam
    without naming the fact table itself.

    **``census`` was added in #183 review.** Two census modules already asserted the
    invariant in their docstrings — ``conform.py`` since #182 and ``reconcile.py`` since
    #183, both now stating it in the narrower **"no code names it"** form this scan
    actually enforces — while this scan covered
    ``pv`` only, so for that subpackage the claim was convention presenting itself as
    enforcement: the precise gap this file's own docstring says it exists to close.

    **``mit`` is absent for a different reason than ``ucsb``, and neither is an
    oversight.** ``mit`` scans clean today, so it could be added; it is left out only
    because no module under it makes the claim, and a guard should follow a claim rather
    than be sprayed across directories. ``ucsb`` *cannot* be added: two modules there name
    ``dwh.votes`` inside f-string error messages today, so adding it would fail. That is a
    pre-existing question about UCSB, deferred rather than silently widened into this
    guard.

    **``clerk`` joined in #763**, starting clean, because ``usvote/clerk/__init__.py``
    makes the claim: its popular-vote load (E17-S14) reads EC facts through
    :mod:`usvote.spine`.
    """
    modules = _modules_under(subpackage)
    assert modules, (
        f"found no modules under usvote/{subpackage}/ — the guard would pass vacuously"
    )
    offenders = [
        py.relative_to(PKG_ROOT).as_posix()
        for py in modules
        if "dwh.votes" in code_only(py.read_text())
    ]
    assert not offenders, (
        "these must not name dwh.votes in code — read EC facts through usvote.spine "
        f"instead: {offenders}"
    )


def test_no_lower_subpackage_imports_the_hybrid_computation() -> None:
    """D015: ``usvote/hybrid.py`` is EC-domain and sits **above** every PV source.

    It reads the resolved EC<->PV join view and the shared roster; a PV source importing it
    would invert the dependency exactly as a ``usvote.warehouse`` back-import would (the
    sibling guard in ``test_warehouse.py``).
    """
    modules = _modules_under(*_LOWER_SUBPACKAGES)
    assert modules, "found no lower-subpackage modules — the guard would pass vacuously"
    offenders = [
        py.relative_to(PKG_ROOT).as_posix()
        for py in modules
        if imports(py.read_text(), "usvote.hybrid")
    ]
    assert not offenders, f"these must not import usvote.hybrid: {offenders}"


@pytest.mark.parametrize(
    "line",
    [
        "import usvote.hybrid",
        "from usvote.hybrid import build_hybrid_frame",
        "from usvote import hybrid",
        "from usvote import config, hybrid",
        "import usvote.hybrid as h",
    ],
)
def test_the_import_guard_catches_every_spelling(line: str) -> None:
    """Including ``from usvote import hybrid`` — the spelling this repo prefers."""
    assert imports(line, "usvote.hybrid")


@pytest.mark.parametrize(
    "line",
    [
        "from usvote import config",
        "import usvote.join",
        "x = 'from usvote import hybrid'",
        '"""A docstring naming from usvote import hybrid."""',
    ],
)
def test_the_import_guard_does_not_over_match(line: str) -> None:
    """A near-miss import, or the words quoted in a string, is not a dependency."""
    assert not imports(line, "usvote.hybrid")


def test_hybrid_is_a_top_level_ec_domain_module() -> None:
    """It belongs beside ``join.py``/``spine.py``, never under a PV subpackage."""
    assert (PKG_ROOT / "hybrid.py").is_file()
    for sub in _LOWER_SUBPACKAGES:
        assert not (PKG_ROOT / sub / "hybrid.py").exists()


@pytest.mark.parametrize("module", ["usvote.hybrid", "usvote.warehouse"])
def test_the_ec_domain_modules_are_importable_without_a_pv_source_importing_back(
    module: str,
) -> None:
    """Import them standalone — a cycle would surface here as an ImportError."""
    __import__(module)


# --- the #140 provenance firewall -------------------------------------------


ABSENCES = PKG_ROOT / "pv" / "absences.py"


def test_the_absence_catalog_imports_nothing_from_ucsb() -> None:
    """The forward direction: the catalog must not be UCSB-derived (D022/D030)."""
    assert not imports(ABSENCES.read_text(), "usvote.ucsb")


def test_the_absence_catalog_reads_no_ucsb_artifact() -> None:
    """Not just imports — no corpus path, no env var, no ``ucsb`` literal in code.

    Over :func:`code_only`, so the module's docstring may explain the UCSB relationship
    (it must, in fact) without the guard punishing accurate documentation.
    """
    source = code_only(ABSENCES.read_text()).lower()
    for needle in ("ucsb", "usvote_ucsb_html_dir"):
        assert needle not in source, (
            f"usvote/pv/absences.py names {needle!r} in code. The catalog's whole value "
            "is that it reaches its classifications without UCSB; explain the "
            "relationship in the docstring instead."
        )


def test_nothing_under_ucsb_imports_the_absence_catalog() -> None:
    """The **back** direction — the one that protects something.

    ``TestRealCorpus`` checks the curated roster against UCSB's. If any ``usvote/ucsb/``
    module imported the catalog, UCSB's roster could inherit the very classifications it
    is supposed to be independently corroborating, and the control test would pass by
    construction while proving nothing.
    """
    modules = _modules_under("ucsb")
    assert modules, "found no modules under usvote/ucsb/ — the guard would pass vacuously"
    offenders = [
        py.relative_to(PKG_ROOT).as_posix()
        for py in modules
        if imports(py.read_text(), "usvote.pv.absences")
    ]
    assert not offenders, (
        "these must not import usvote.pv.absences — it would make the "
        f"TestRealCorpus cross-source control test circular: {offenders}"
    )


#: Derives the curated roster in a **fresh interpreter** with ``usvote.ucsb`` made
#: unimportable, then reports what it observed. Proving the property beats grepping for
#: it: a lazy in-function import, or a transitive one through ``usvote.pv.status``, would
#: survive both static checks above and die here. Run as a subprocess rather than by
#: deleting from ``sys.modules`` — that leaks into every test that follows.
_NO_UCSB_PROGRAM = """
import sys


class _BlockUCSB:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "usvote.ucsb" or fullname.startswith("usvote.ucsb."):
            raise ImportError(f"usvote.ucsb is unimportable in this process: {fullname}")
        return None


sys.meta_path.insert(0, _BlockUCSB())

import pandas as pd

from usvote.pv.absences import build_curated_roster
from usvote.pv.status import PV_STATUS_LEGISLATURE_CHOSEN, PV_STATUS_POPULAR_VOTE

LEGISLATURE = ["Delaware", "Georgia", "Louisiana", "New York", "South Carolina",
               "Vermont"]
frame = pd.DataFrame(
    [{"year": 1824, "state": s, "is_total": False, "total_electoral_votes": 5}
     for s in [*LEGISLATURE, "Pennsylvania"]]
    + [{"year": 1824, "state": None, "is_total": True, "total_electoral_votes": 99}]
)
roster = build_curated_roster(frame, source="PROOF", years=[1824])
by_state = dict(zip(roster["state"], roster["pv_status"]))

assert len(roster) == 7, roster
assert all(by_state[s] == PV_STATUS_LEGISLATURE_CHOSEN for s in LEGISLATURE), by_state
assert by_state["Pennsylvania"] == PV_STATUS_POPULAR_VOTE, by_state
assert "usvote.ucsb" not in sys.modules, sorted(sys.modules)
print("OK")
"""


def test_the_curated_roster_derives_with_ucsb_unimportable() -> None:
    """The strongest form of the firewall: prove it, don't grep it."""
    result = subprocess.run(
        [sys.executable, "-c", _NO_UCSB_PROGRAM],
        capture_output=True,
        text=True,
        cwd=PKG_ROOT.parents[1],
    )
    assert result.returncode == 0, (
        f"deriving the curated roster reached usvote.ucsb.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )
    assert result.stdout.strip().endswith("OK")


#: The same blocker, applied to the module that builds the **public artifact** (#139).
#: `build_curated_roster` proving itself UCSB-free is necessary but not sufficient: what
#: matters for D030 is that the whole snapshot build — imports and all — never reaches
#: UCSB, which is the claim D048 makes and the reason the pre-1976 `pv_status` may ship.
_NO_UCSB_SNAPSHOT_PROGRAM = """
import sys


class _BlockUCSB:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "usvote.ucsb" or fullname.startswith("usvote.ucsb."):
            raise ImportError(f"usvote.ucsb is unimportable in this process: {fullname}")
        return None


sys.meta_path.insert(0, _BlockUCSB())

import usvote.snapshot  # the public snapshot build, DB stack and all

assert hasattr(usvote.snapshot, "derive_curated_pv_status_roster")
assert "usvote.ucsb" not in sys.modules, sorted(sys.modules)
print("OK")
"""


def test_the_snapshot_build_imports_with_ucsb_unimportable() -> None:
    """The public snapshot build reaches no UCSB code, proven rather than asserted.

    D048's licensing claim rests on this: the pre-1976 ``pv_status`` values may ship
    because they come from the in-repo catalog over the EC spine, not from UCSB's
    roster. A stray import — added later for convenience, or arriving transitively —
    would quietly make the claim false while every other test stayed green.
    """
    result = subprocess.run(
        [sys.executable, "-c", _NO_UCSB_SNAPSHOT_PROGRAM],
        capture_output=True,
        text=True,
        cwd=PKG_ROOT.parents[1],
    )
    assert result.returncode == 0, (
        f"importing usvote.snapshot reached usvote.ucsb.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )
    assert result.stdout.strip().endswith("OK")


def test_the_ucsb_blocker_in_that_program_actually_blocks() -> None:
    """Non-vacuity: if the blocker were inert the proof above would prove nothing."""
    probe = _NO_UCSB_PROGRAM.replace(
        'print("OK")', 'import usvote.ucsb.transform\nprint("NOT BLOCKED")'
    )
    result = subprocess.run(
        [sys.executable, "-c", probe],
        capture_output=True,
        text=True,
        cwd=PKG_ROOT.parents[1],
    )
    assert result.returncode != 0
    assert "unimportable in this process" in result.stderr


# --- usvote/apportionment.py: the dependency-free EC-domain family (#182) ---

#: What :mod:`usvote.apportionment` is allowed to import from inside the package.
#:
#: Exactly one module, and that is the point: its placement at the top level (architect
#: review C1) rests on it being pure election-domain, so the first import of a source
#: subpackage — or of the DB/pandas stack — would falsify the reason it lives there.
_APPORTIONMENT_ALLOWED_USVOTE_IMPORTS = frozenset({"usvote.years"})

#: The import roots a dependency-free module may use besides ``usvote`` itself: the
#: standard library, read from the running interpreter rather than written out, so a new
#: stdlib import needs no edit here. An allow-list, not a deny-list of the heavy stack: a
#: deny-list let ``numpy``, or any third-party name nobody thought to list, through.
_STDLIB_ROOTS = frozenset(sys.stdlib_module_names) | {"__future__"}


def _non_stdlib_imports(imported: set[str]) -> list[str]:
    """The imported names whose root is neither ``usvote`` nor the standard library."""
    return sorted(
        name
        for name in imported
        if name.split(".")[0] not in _STDLIB_ROOTS and name.split(".")[0] != "usvote"
    )


def test_the_stdlib_allow_list_rejects_a_third_party_import() -> None:
    """Non-vacuity for the two scans below: a third-party root is reported."""
    assert _non_stdlib_imports(
        {"numpy", "numpy.linalg", "json", "collections.abc", "__future__", "usvote.years"}
    ) == ["numpy", "numpy.linalg"]


def _imported_names(source: str) -> set[str]:
    """Every module name ``source`` imports, in any spelling."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return names


def test_the_apportionment_module_is_dependency_free() -> None:
    """Its docstring claims stdlib + ``usvote.years`` only; this is what checks it.

    An unenforced claim about a module's dependencies is the defect class this repo keeps
    finding: the sentence stays true-looking while an import quietly makes it false, and
    the reader who trusts it stops looking. #183 and #184 will both import this module, so
    the property has to hold for them rather than only today.
    """
    source = (PKG_ROOT / "apportionment.py").read_text(encoding="utf-8")
    imported = _imported_names(source)
    usvote_imports = {name for name in imported if name.split(".")[0] == "usvote"}
    # `from usvote.years import ec_ingest_years` contributes both the module and the name.
    offenders = {
        name
        for name in usvote_imports
        if not any(
            name == allowed or name.startswith(f"{allowed}.")
            for allowed in _APPORTIONMENT_ALLOWED_USVOTE_IMPORTS
        )
    }
    assert not offenders, (
        f"usvote.apportionment must import only "
        f"{sorted(_APPORTIONMENT_ALLOWED_USVOTE_IMPORTS)} from the package; found "
        f"{sorted(offenders)}"
    )
    third_party = _non_stdlib_imports(imported)
    assert not third_party, (
        f"usvote.apportionment must import only the standard library and "
        f"usvote.years; found {third_party}"
    )


#: Makes the heavy stack unimportable, then imports the module and uses it.
#:
#: ``find_spec`` is the **only** working spelling: ``find_module`` was removed in Python
#: 3.12, so a blocker written that way is silently inert and the guard proves nothing. The
#: companion non-vacuity test below is what catches that, and it caught exactly this while
#: #182 was being written.
_HEAVY_BLOCK_PREAMBLE = """
import sys

_BLOCKED = {"pandas", "psycopg2", "requests", "geopandas", "matplotlib", "bs4"}


class _BlockHeavy:
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split(".")[0] in _BLOCKED:
            raise ImportError(f"{fullname} is unimportable in this process")
        return None


sys.meta_path.insert(0, _BlockHeavy())
"""

_APPORTIONMENT_PROGRAM = _HEAVY_BLOCK_PREAMBLE + """
from usvote.apportionment import GOVERNING_CENSUS_BY_ELECTION, governing_census_year

assert governing_census_year(1924) == 1910, "the 1920 gap is not applied"
assert len(GOVERNING_CENSUS_BY_ELECTION) == 51, len(GOVERNING_CENSUS_BY_ELECTION)
assert not _BLOCKED & set(sys.modules), sorted(_BLOCKED & set(sys.modules))
print("OK")
"""

# The non-vacuity twin: a module that genuinely needs pandas must FAIL under the same
# preamble. Without this, a blocker that stopped blocking would leave every assertion above
# passing by inspecting nothing.
_HEAVY_CONSUMER_PROGRAM = _HEAVY_BLOCK_PREAMBLE + """
import usvote.census.conform  # needs pandas
print("IMPORTED")
"""


def test_the_apportionment_module_imports_with_the_heavy_stack_blocked() -> None:
    """The structural proof, not a re-reading of the import list.

    A scan over import statements cannot see a **transitive** dependency, and
    ``usvote.years`` could grow one. Importing in a fresh interpreter with pandas, psycopg2
    and the rest made unimportable proves the property — the technique the D030 firewall
    guards above use for ``usvote.ucsb``.
    """
    result = subprocess.run(
        [sys.executable, "-c", _APPORTIONMENT_PROGRAM],
        capture_output=True,
        text=True,
        cwd=PKG_ROOT.parents[1],
    )
    assert result.returncode == 0, (
        f"usvote.apportionment could not be imported without the heavy stack.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )
    assert "OK" in result.stdout


def test_the_heavy_stack_blocker_is_not_inert() -> None:
    """Non-vacuity: the blocker must actually block.

    ``usvote.census.conform`` imports pandas, so under the same preamble it must fail. This
    exists because the first version of the guard above used ``find_module``, which Python
    3.12 removed — the subprocess happily imported pandas and the guard passed while
    proving nothing.
    """
    result = subprocess.run(
        [sys.executable, "-c", _HEAVY_CONSUMER_PROGRAM],
        capture_output=True,
        text=True,
        cwd=PKG_ROOT.parents[1],
    )
    assert result.returncode != 0, (
        "the import blocker is inert — a pandas-importing module loaded under it, so the "
        f"guard above proves nothing. stdout: {result.stdout}"
    )
    assert "unimportable in this process" in result.stderr


def test_the_apportionment_module_is_top_level_not_under_a_source_subpackage() -> None:
    """Architect review C1: it is election-domain, so it sits beside ``years.py``.

    Under ``usvote/census/`` the first non-census consumer — a warehouse query, or #183 as
    an EC-side reconciliation — would have to import *up* from a source subpackage, which
    is the D015 inversion.
    """
    assert (PKG_ROOT / "apportionment.py").is_file()
    for sub in _LOWER_SUBPACKAGES:
        assert not (PKG_ROOT / sub / "apportionment.py").exists(), (
            f"usvote/{sub}/apportionment.py would invert D015 — the module is "
            f"election-domain and belongs at the top level"
        )


# --- usvote/party.py and the nominating-party build (#385, D077) ------------


def test_the_party_module_is_dependency_free() -> None:
    """``usvote.party`` imports nothing from the package and nothing heavy.

    Both :mod:`usvote.transform` (pandas) and :mod:`usvote.load` (psycopg2) import it,
    so it must drag neither stack into the other — the :mod:`usvote.count_status`
    shape. Unlike :mod:`usvote.apportionment` it imports no ``usvote`` module at all:
    its year ranges are written out rather than read from :mod:`usvote.years`.
    """
    imported = _imported_names((PKG_ROOT / "party.py").read_text(encoding="utf-8"))
    usvote_imports = sorted(n for n in imported if n.split(".")[0] == "usvote")
    assert not usvote_imports, (
        f"usvote.party must import nothing from the package; found {usvote_imports}"
    )
    third_party = _non_stdlib_imports(imported)
    assert not third_party, f"usvote.party must stay stdlib-only; found {third_party}"


def test_the_party_catalog_module_imports_only_the_party_module() -> None:
    """``usvote.party_catalog`` (#387) is stdlib-only, and its only ``usvote`` import is
    :mod:`usvote.party`.

    :mod:`usvote.transform` (pandas) imports it for its default catalog, and
    :mod:`usvote.snapshot` for the keyed note pin, so it must stay as light as the
    vocabulary it builds on.
    """
    source = (PKG_ROOT / "party_catalog.py").read_text(encoding="utf-8")
    imported = _imported_names(source)
    usvote_imports = sorted(n for n in imported if n.split(".")[0] == "usvote")
    # ``_imported_names`` also lists each ``from usvote.party import X`` as
    # ``usvote.party.X``; every one must be the party module or a name from it.
    assert "usvote.party" in usvote_imports, usvote_imports
    others = [
        n for n in usvote_imports if n != "usvote.party" and not n.startswith("usvote.party.")
    ]
    assert not others, f"usvote.party_catalog may import only usvote.party: {others}"
    third_party = _non_stdlib_imports(imported)
    assert not third_party, f"usvote.party_catalog must stay stdlib-only: {third_party}"


_PARTY_PROGRAM = _HEAVY_BLOCK_PREAMBLE + """
from usvote.party import NOMINATING_PARTIES, TABLE1_TOKEN_MAP, build_party_value_check
from usvote.party_catalog import CURATED_BY_KEY

assert CURATED_BY_KEY[(1860, "John Bell")].party == "constitutional_union"
assert TABLE1_TOKEN_MAP[(1912, "P")] == "progressive_1912"
assert "no_nomination" in NOMINATING_PARTIES
assert build_party_value_check().startswith("CHECK (nominating_party IN (")
assert not _BLOCKED & set(sys.modules), sorted(_BLOCKED & set(sys.modules))
print("OK")
"""


def test_the_party_module_imports_with_the_heavy_stack_blocked() -> None:
    """The structural proof, catching a transitive import the scan above cannot see.

    Its non-vacuity twin is :func:`test_the_heavy_stack_blocker_is_not_inert`, which
    runs the same preamble against a module that needs pandas.
    """
    result = subprocess.run(
        [sys.executable, "-c", _PARTY_PROGRAM],
        capture_output=True,
        text=True,
        cwd=PKG_ROOT.parents[1],
    )
    assert result.returncode == 0, (
        f"usvote.party could not be imported without the heavy stack.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )
    assert "OK" in result.stdout


#: The nominating-party authorities (the vocabulary and the curated catalog) and the MIT
#: check. D077: MIT is a check, never a source, so no PV source may read the party
#: authority or feed the check from below.
_PARTY_MODULES = ("usvote.party", "usvote.party_catalog", "usvote.party_check")


def _names_the_builder(source: str) -> bool:
    return "build_candidate_party" in code_only(source)


def test_no_lower_subpackage_imports_the_party_modules_or_the_builder() -> None:
    """Nothing under a lower subpackage (``_LOWER_SUBPACKAGES``) reaches the party.

    D077 makes ``dwh.candidate_party`` the authority and MIT's party a check on it. A PV
    source importing the vocabulary, the check or the table's builder would make the
    check read what the source itself supplied — the circularity the #140 firewall
    above guards against for UCSB.

    **A forward flag for E17-S14, recorded here because this guard will meet it.**
    ``clerk`` joined the scan in #763. D141 (9)'s rule for a Clerk row's ``party`` needs
    the heading map's party-code sets, and that map is an E17-S8 top-level module that
    imports :mod:`usvote.party`. This guard is not transitive: ``clerk`` importing the
    heading map would pass it while reaching the vocabulary one step removed. S14's
    architect rules on that explicitly rather than discovering it.
    """
    modules = _modules_under(*_LOWER_SUBPACKAGES)
    assert modules, "found no lower-subpackage modules — the guard would pass vacuously"
    offenders = sorted(
        f"{py.relative_to(PKG_ROOT).as_posix()}: {what}"
        for py in modules
        for what in (
            *(m for m in _PARTY_MODULES if imports(py.read_text(), m)),
            *(["build_candidate_party"] if _names_the_builder(py.read_text()) else []),
        )
    )
    assert not offenders, (
        f"these must not reach the nominating-party build (D077): {offenders}"
    )


@pytest.mark.parametrize(
    "line",
    [
        "from usvote import party",
        "from usvote.party_check import assert_db_mit_party_agrees",
        "import usvote.party",
        "from usvote.party_catalog import CATALOG",
    ],
)
def test_the_party_import_guard_sees_every_spelling(line: str) -> None:
    """Non-vacuity for the guard above: each spelling of the import is caught."""
    assert any(imports(line, m) for m in _PARTY_MODULES)


def test_the_builder_guard_sees_a_call_but_not_prose() -> None:
    """Non-vacuity: a call is caught; a docstring that names the builder is not."""
    assert _names_the_builder("from usvote import transform\n"
                              "transform.build_candidate_party([], a, b)\n")
    assert not _names_the_builder('"""Mentions build_candidate_party in prose."""\n')


def test_the_party_modules_are_top_level() -> None:
    """All three are EC-domain, beside ``spine.py``; none belongs under a source."""
    for name in ("party.py", "party_catalog.py", "party_check.py"):
        assert (PKG_ROOT / name).is_file()
        for sub in _LOWER_SUBPACKAGES:
            assert not (PKG_ROOT / sub / name).exists(), f"usvote/{sub}/{name}"


# --- the Clerk source (#763, E17-S7) --------------------------------------------

#: The source subpackages, as dotted modules. ``pv`` is not one: it is the shared,
#: source-neutral contract that top-level modules import by design.
_SOURCES = ("usvote.mit", "usvote.ucsb", "usvote.census", "usvote.clerk")

#: The two composition roots, which sit above every source (D027).
_COMPOSITION_ROOTS = frozenset({"warehouse.py", "__main__.py"})

#: The repository root, for the checks that read files outside the package.
REPO_ROOT = PKG_ROOT.parents[1]


def _top_level_modules() -> list[Path]:
    return sorted(PKG_ROOT.glob("*.py"))


def _all_package_modules() -> list[Path]:
    return sorted(PKG_ROOT.rglob("*.py"))


@pytest.mark.parametrize("source", _SOURCES)
def test_no_top_level_module_but_the_roots_imports_a_source(source: str) -> None:
    """D006/D015: the EC spine never depends on a source, in **any** import spelling.

    ``test_ec_corpus.py``'s ``test_no_top_level_module_imports_a_source_subpackage``
    reads ``import``/``from`` lines for the dotted name, so it misses
    ``from usvote import clerk``, the spelling this repo prefers. This one parses.
    """
    modules = [p for p in _top_level_modules() if p.name not in _COMPOSITION_ROOTS]
    assert modules, "found no top-level modules — the guard would pass vacuously"
    offenders = [p.name for p in modules if imports(p.read_text(), source)]
    assert not offenders, f"only warehouse.py/__main__.py may import {source}: {offenders}"


#: What nothing under ``usvote/clerk/`` may import: the two composition roots, the
#: hybrid core, and every other source (D015: source → shared, never source → source).
_CLERK_MUST_NOT_IMPORT = (
    "usvote.warehouse",
    "usvote.__main__",
    "usvote.hybrid",
    "usvote.mit",
    "usvote.ucsb",
    "usvote.census",
)


def test_nothing_under_clerk_imports_the_roots_or_another_source() -> None:
    """D015: dependencies run source → shared, never source → source or upward."""
    modules = _modules_under("clerk")
    assert modules, "found no modules under usvote/clerk/ — the guard would pass vacuously"
    offenders = sorted(
        f"{py.relative_to(PKG_ROOT).as_posix()}: {m}"
        for py in modules
        for m in _CLERK_MUST_NOT_IMPORT
        if imports(py.read_text(), m)
    )
    assert not offenders, f"usvote/clerk/ must not import these: {offenders}"


#: The one module the reverse guard below forbids, shared with its twin.
_CLERK = ("usvote.clerk",)


def test_no_other_lower_subpackage_imports_clerk() -> None:
    """The reverse direction. Above all ``pv/overlap.py``: when E17-S15 compares the
    Clerk with MIT there, it takes frames by injection and names ``SOURCE_CLERK``; it
    never imports ``usvote.clerk``."""
    modules = _modules_under(*(s for s in _LOWER_SUBPACKAGES if s != "clerk"))
    assert modules, "found no lower-subpackage modules — the guard would pass vacuously"
    offenders = [
        py.relative_to(PKG_ROOT).as_posix()
        for py in modules
        for m in _CLERK
        if imports(py.read_text(), m)
    ]
    assert not offenders, f"these must not import usvote.clerk: {offenders}"


#: Each guard above, by the list of modules it forbids.
_CLERK_GUARD_LISTS: dict[str, tuple[str, ...]] = {
    "top-level": _SOURCES,
    "clerk-down": _CLERK_MUST_NOT_IMPORT,
    "reverse": _CLERK,
}


@pytest.mark.parametrize(
    ("line", "module", "guard"),
    [
        ("from usvote import clerk", "usvote.clerk", "top-level"),
        ("import usvote.clerk", "usvote.clerk", "reverse"),
        ("from usvote.clerk.sources import CLERK_EDITIONS", "usvote.clerk", "reverse"),
        ("from usvote import config, census", "usvote.census", "clerk-down"),
        ("from usvote.mit import read", "usvote.mit", "clerk-down"),
        ("from usvote import ucsb", "usvote.ucsb", "clerk-down"),
        ("import usvote.warehouse as w", "usvote.warehouse", "clerk-down"),
        ("from usvote import __main__", "usvote.__main__", "clerk-down"),
        ("from usvote.hybrid import build_hybrid_frame", "usvote.hybrid", "clerk-down"),
    ],
)
def test_each_clerk_import_guard_catches_its_spellings(
    line: str, module: str, guard: str
) -> None:
    """Non-vacuity, per guard: the module is on that guard's own list, and the
    spelling is caught. Removing a module from a list turns its case red."""
    assert module in _CLERK_GUARD_LISTS[guard]
    assert imports(line, module)


@pytest.mark.parametrize(
    ("line", "module"),
    [
        ("import usvote.clerkish", "usvote.clerk"),
        ("from usvote.mit import read", "usvote.ucsb"),
        ("from usvote import config", "usvote.census"),
        ('"""from usvote import clerk"""', "usvote.clerk"),
    ],
)
def test_the_clerk_import_guards_do_not_over_match(line: str, module: str) -> None:
    assert not imports(line, module)


def test_clerk_reads_no_ucsb_artifact() -> None:
    """The D022/D030 firewall on the Clerk side: no ``ucsb`` in code, imports or not.

    The Clerk becomes *the* public popular-vote source (E17-S19), so it must never
    read UCSB's corpus or name it. Over :func:`code_only`, so docstrings may explain
    the relationship. The needle ``ucsb`` covers ``USVOTE_UCSB_HTML_DIR`` too. (A
    subprocess proof with ``usvote.ucsb`` unimportable waits for E17-S14, when there is
    a Clerk pipeline to prove it on.)
    """
    modules = _modules_under("clerk")
    assert modules, "found no modules under usvote/clerk/ — the guard would pass vacuously"
    offenders = sorted(
        py.relative_to(PKG_ROOT).as_posix()
        for py in modules
        if "ucsb" in code_only(py.read_text()).lower()
    )
    assert not offenders, f"usvote/clerk/ names UCSB in code: {offenders}"


def test_the_ucsb_needle_is_seen_in_code_but_not_in_prose() -> None:
    """Non-vacuity for the firewall scan above."""
    assert "ucsb" in code_only('d = os.environ["USVOTE_UCSB_HTML_DIR"]\n').lower()
    assert "ucsb" not in code_only('"""UCSB is never read here."""\n').lower()


def test_the_clerk_edition_catalog_is_stdlib_only() -> None:
    """``usvote/clerk/sources.py`` imports nothing outside the standard library.

    The transcription validator (E17-S8) and the transform (E17-S14) import the
    catalog to bind each transcription to its pin; neither may pull in ``requests``.
    """
    imported = _imported_names((PKG_ROOT / "clerk" / "sources.py").read_text())
    usvote_imports = sorted(n for n in imported if n.split(".")[0] == "usvote")
    assert not usvote_imports, f"sources.py imports from the package: {usvote_imports}"
    third_party = _non_stdlib_imports(imported)
    assert not third_party, f"sources.py must stay stdlib-only; found {third_party}"


def test_the_transcription_module_is_stdlib_only() -> None:
    """``usvote/transcription.py`` imports nothing outside the standard library (#764).

    It is top-level so that E17-S8c's checks, E17-S14's load and E17-S17's gate in the
    snapshot build can all read transcriptions, which no top-level module could do from
    under ``usvote/clerk/``; the edition pins are passed in, not imported (D145).
    """
    imported = _imported_names((PKG_ROOT / "transcription.py").read_text())
    usvote_imports = sorted(n for n in imported if n.split(".")[0] == "usvote")
    assert not usvote_imports, f"transcription.py imports {usvote_imports}"
    third_party = _non_stdlib_imports(imported)
    assert not third_party, f"transcription.py must stay stdlib-only; {third_party}"


#: The modules that may read a Clerk transcription without its checksums and
#: corrections. Every other reader of the figures goes through
#: ``usvote.transcription_checks.load_checked_edition`` (#786, D146 (8)).
_UNCHECKED_EDITION_READERS = frozenset({"transcription.py", "transcription_checks.py"})
_UNCHECKED_READ_FUNCTIONS = ("read_transcription", "assert_transcription_valid")


def _reads_an_edition_unchecked(source: str) -> bool:
    imported = {
        alias.name
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
    }
    return any(
        name in imported or _names_attribute(source, name)
        for name in _UNCHECKED_READ_FUNCTIONS
    )


def test_only_the_transcription_modules_read_an_edition_unchecked() -> None:
    """No module under ``usvote/`` but the two transcription modules calls
    ``read_transcription`` or ``assert_transcription_valid``, which return figures
    with no checksum run and no correction applied (D146 (8)). E17-S14's load and
    E17-S17's gate read editions through ``load_checked_edition``."""
    readers = {
        py.relative_to(PKG_ROOT).as_posix()
        for py in PKG_ROOT.rglob("*.py")
        if _reads_an_edition_unchecked(py.read_text())
    }
    assert "transcription_checks.py" in readers, "the guard found no reader"
    assert readers <= _UNCHECKED_EDITION_READERS, sorted(
        readers - _UNCHECKED_EDITION_READERS
    )


@pytest.mark.parametrize(
    "source",
    [
        "from usvote.transcription import read_transcription",
        "from usvote.transcription import assert_transcription_valid as check",
        "import usvote.transcription as tr\ntr.read_transcription(p)",
        "from usvote import transcription\ntranscription.assert_transcription_valid(p)",
    ],
)
def test_the_unchecked_reader_scan_sees_every_spelling(source: str) -> None:
    """Non-vacuity for the guard above."""
    assert _reads_an_edition_unchecked(source)


#: The one module that may call the sums-only loader (#796, D151): it reads an edition
#: whose readings are incomplete, which ``load_checked_edition`` refuses.
_SUMMED_EDITION_READERS = frozenset({"clerk/match.py"})


def _calls_the_sums_only_loader(source: str) -> bool:
    imported = {
        alias.name
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
    }
    return "load_summed_edition" in imported or _names_attribute(
        source, "load_summed_edition"
    )


def test_only_the_matcher_calls_the_sums_only_loader() -> None:
    """``load_summed_edition`` checks the sums but not the readings: the second entry
    point D151 (1) adds to D146 (8), with one pinned caller in the package; every other
    reader of the figures goes through ``load_checked_edition``. It scans ``usvote/``, as
    the D146 (8) guard above does. The defining module is excluded by its path, so a
    caller planted under the same file name elsewhere is still seen."""
    callers = {
        py.relative_to(PKG_ROOT).as_posix()
        for py in PKG_ROOT.rglob("*.py")
        if py.relative_to(PKG_ROOT).as_posix() != "transcription_checks.py"
        and _calls_the_sums_only_loader(py.read_text())
    }
    assert "clerk/match.py" in callers, "the guard found no caller"
    assert callers <= _SUMMED_EDITION_READERS, sorted(callers - _SUMMED_EDITION_READERS)


@pytest.mark.parametrize(
    "source",
    [
        "from usvote.transcription_checks import load_summed_edition",
        "from usvote.transcription_checks import load_summed_edition as load",
        "import usvote.transcription_checks as tc\ntc.load_summed_edition(p)",
        "from usvote import transcription_checks\n"
        "transcription_checks.load_summed_edition(p, corrections=())",
        "getattr(tc, 'load_summed_edition')",
    ],
)
def test_the_sums_only_loader_scan_sees_every_spelling(source: str) -> None:
    """Non-vacuity for the guard above: a planted caller is seen."""
    assert _calls_the_sums_only_loader(source)


def test_only_the_clerk_command_imports_the_matcher() -> None:
    """One hop (D151): ``usvote.clerk.match`` is reached only from ``python -m
    usvote.clerk``, so no build step comes to depend on reader files."""
    importers = _importers("usvote.clerk.match")
    assert importers == {"clerk/__main__.py"}, sorted(importers)


def test_the_transcription_checks_module_imports_only_the_reader() -> None:
    """``usvote/transcription_checks.py`` imports only the standard library and
    ``usvote.transcription`` (#786, D146 (1)).

    E17-S14's load and E17-S17's gate in the snapshot build call its
    ``load_checked_edition``, and no top-level module but the composition roots may
    import ``usvote.clerk``; an import of anything else would carry that dependency
    into both.
    """
    imported = _imported_names((PKG_ROOT / "transcription_checks.py").read_text())
    usvote_imports = {n for n in imported if n.split(".")[0] == "usvote"}
    others = sorted(
        n
        for n in usvote_imports
        if n != "usvote.transcription" and not n.startswith("usvote.transcription.")
    )
    assert "usvote.transcription" in usvote_imports, "the scan found no import"
    assert not others, f"transcription_checks.py imports {others}"
    third_party = _non_stdlib_imports(imported)
    assert not third_party, f"transcription_checks.py must stay stdlib-only; {third_party}"


#: The ``usvote`` modules each ruling module may import (#787, D147): the heading map
#: reads the party vocabulary and the reader's types; the ruled cases read the reader's
#: types and the heading map's check. E17-S14 reads both (its party check the map, its
#: load the full ruling check) and E17-S19's snapshot the ruled cases, and no top-level
#: module but the composition roots may import ``usvote.clerk``.
_RULING_MODULE_IMPORTS = {
    "transcription_headings.py": frozenset({"usvote.party", "usvote.transcription"}),
    "transcription_rulings.py": frozenset(
        {"usvote.transcription", "usvote.transcription_headings"}
    ),
}


def _usvote_modules_imported(imported: set[str]) -> frozenset[str]:
    """The ``usvote`` modules named by ``imported``, dropping the imported names
    (``usvote.party.PARTY_COMPONENTS`` → ``usvote.party``)."""
    modules = set()
    for name in imported:
        parts = name.split(".")
        if parts[0] != "usvote":
            continue
        modules.add(".".join(parts[:2]) if len(parts) > 1 else name)
    return frozenset(modules)


@pytest.mark.parametrize("module", sorted(_RULING_MODULE_IMPORTS))
def test_each_ruling_module_imports_only_its_allowed_modules(module: str) -> None:
    """``transcription_headings.py`` and ``transcription_rulings.py`` are stdlib-only
    and import exactly their allowed ``usvote`` modules (#787, D147); the scan finds
    every allowed import, so it is not vacuous. An AST import scan cannot see a
    dynamic import, so neither module may use ``importlib`` or ``__import__``."""
    source = (PKG_ROOT / module).read_text()
    imported = _imported_names(source)
    assert _usvote_modules_imported(imported) == _RULING_MODULE_IMPORTS[module]
    assert not {n for n in imported if n.split(".")[0] == "importlib"}
    assert not _names_attribute(source, "__import__")
    third_party = _non_stdlib_imports(imported)
    assert not third_party, f"{module} must stay stdlib-only; {third_party}"


def test_the_ruling_import_scan_sees_a_third_module() -> None:
    """Non-vacuity: an import of another ``usvote`` module changes the set."""
    imported = _imported_names(
        "from usvote.party import NO_NOMINATION\n"
        "from usvote.transcription import Transcription\n"
        "from usvote.clerk.sources import CLERK_EDITIONS\n"
    )
    assert _usvote_modules_imported(imported) == frozenset(
        {"usvote.party", "usvote.transcription", "usvote.clerk"}
    )


#: The modules that may read the transcribed electoral-vote cells (D145 (5), as
#: clarified during #764's review). Each is a record of the print, never an
#: electoral-vote fact: the spine supplies those (D006), and D024 §5 keeps elector
#: counts out of structured warehouse columns. A story that needs the cells adds itself
#: here, with the ruling that lets it: ``transcription_checks.py`` adds up the
#: electoral-vote columns against their printed totals and checks the figure a
#: correction says a cell prints, and never supplies an electoral-vote figure (#786,
#: D146 (7)).
_ELECTORAL_CELL_READERS = frozenset({"transcription.py", "transcription_checks.py"})


def _names_attribute(source: str, attr: str) -> bool:
    """Whether ``source`` names ``attr`` as an attribute, a name or a string."""
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Attribute) and node.attr == attr:
            return True
        if isinstance(node, ast.Name) and node.id == attr:
            return True
        if isinstance(node, ast.Constant) and node.value == attr:
            return True
        if isinstance(node, ast.keyword) and node.arg == attr:
            return True
    return False


def test_only_allowlisted_modules_read_electoral_cells() -> None:
    """No module outside :data:`_ELECTORAL_CELL_READERS` names ``electoral_cells``
    (#764). Scans ``usvote/`` and ``dashboard/``.

    This proves only that the name is absent elsewhere. A generic serializer
    (``dataclasses.asdict``, ``vars``) would still carry the field without naming it,
    and ``scripts/`` is not scanned; E17-S14's acceptance criteria cover the load path.
    """
    roots = [PKG_ROOT, PKG_ROOT.parents[1] / "dashboard"]
    readers = {
        py.relative_to(PKG_ROOT).as_posix() if py.is_relative_to(PKG_ROOT) else str(py)
        for root in roots
        for py in root.rglob("*.py")
        if _names_attribute(py.read_text(), "electoral_cells")
    }
    assert "transcription.py" in readers, "the guard found no reader: it scans nothing"
    assert _electoral_reader_problems(readers) == []


def _electoral_reader_problems(readers: set[str]) -> list[str]:
    """Every reader outside :data:`_ELECTORAL_CELL_READERS`, and every stale entry whose
    module no longer reads the field."""
    unexpected = sorted(readers - _ELECTORAL_CELL_READERS)
    stale = sorted(_ELECTORAL_CELL_READERS - readers)
    return [f"not allowlisted: {m}" for m in unexpected] + [
        f"stale allowlist entry: {m}" for m in stale
    ]


def test_the_electoral_reader_comparison_runs_both_ways() -> None:
    """Non-vacuity for the comparison: a planted reader and a stale entry each fail."""
    readers = {"transcription.py", "transcription_checks.py"}
    assert _electoral_reader_problems({*readers, "clerk/load.py"}) == [
        "not allowlisted: clerk/load.py"
    ]
    assert _electoral_reader_problems({"transcription.py"}) == [
        "stale allowlist entry: transcription_checks.py"
    ]


def test_the_electoral_cell_scan_catches_each_spelling() -> None:
    """Non-vacuity for the scan above: each way of reaching the field is caught."""
    for source in (
        "row.electoral_cells",
        "getattr(row, 'electoral_cells')",
        "electoral_cells = 1",
        "Row(electoral_cells={})",
    ):
        assert _names_attribute(source, "electoral_cells"), source
    assert not _names_attribute("row.cells", "electoral_cells")


def _assigns(source: str, name: str) -> bool:
    """Whether ``source`` binds ``name`` at any level (plain or annotated assignment)."""
    for node in ast.walk(ast.parse(source)):
        targets: list[ast.expr] = []
        if isinstance(node, ast.Assign):
            targets = list(node.targets)
        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
        if any(isinstance(t, ast.Name) and t.id == name for t in targets):
            return True
    return False


def test_the_clerk_source_literal_lives_in_pv_source() -> None:
    """AC: ``SOURCE_CLERK`` is defined in ``usvote/pv/source.py``, not in the subpackage
    (the D006 ``source -> pv`` direction), and its value is pinned."""
    from usvote.pv.source import SOURCE_CLERK

    assert SOURCE_CLERK == "CLERK"
    assert _assigns((PKG_ROOT / "pv" / "source.py").read_text(), "SOURCE_CLERK")
    offenders = [
        py.relative_to(PKG_ROOT).as_posix()
        for py in _modules_under("clerk")
        if _assigns(py.read_text(), "SOURCE_CLERK")
    ]
    assert not offenders, f"SOURCE_CLERK must not be defined under clerk/: {offenders}"


def test_the_assignment_scan_sees_both_forms() -> None:
    """Non-vacuity for the scan above."""
    assert _assigns('SOURCE_CLERK = "CLERK"\n', "SOURCE_CLERK")
    assert _assigns('SOURCE_CLERK: str = "CLERK"\n', "SOURCE_CLERK")
    assert not _assigns("from usvote.pv.source import SOURCE_CLERK\n", "SOURCE_CLERK")


def _tracked(pattern: str) -> list[str]:
    result = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "ls-files", "--", pattern],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.split()


def test_no_pdf_is_tracked() -> None:
    """D138 (b): the Clerk's PDFs are never committed.

    ``.gitignore`` ignores ``*.pdf``, but ``git add -f`` bypasses an ignore rule, so
    this reads what git actually tracks.
    """
    assert _tracked("*.pdf") == []


def test_the_tracked_file_listing_lists_tracked_files() -> None:
    """Non-vacuity for the scan above: the same call finds this very file."""
    assert "tests/unit/test_layering.py" in _tracked("*.py")


# The D138 (e) guard: the PDF corpus is a verification input, never a build input.

#: Which modules may import each corpus-facing Clerk module. Everything else under
#: ``usvote/`` (the warehouse, the pipeline, the snapshot, any future Clerk stage)
#: reads transcriptions only.
_CORPUS_IMPORTERS = {
    "usvote.clerk.scrape": frozenset({"clerk/__main__.py"}),
    "usvote.clerk.config": frozenset({"clerk/__main__.py", "clerk/scrape.py"}),
}


def _importers(module: str) -> set[str]:
    return {
        py.relative_to(PKG_ROOT).as_posix()
        for py in _all_package_modules()
        if imports(py.read_text(), module)
    }


@pytest.mark.parametrize("module", sorted(_CORPUS_IMPORTERS))
def test_only_the_corpus_commands_reach_the_clerk_corpus(module: str) -> None:
    """D138 (e): no warehouse-build step, pipeline or snapshot can come to need the PDFs.

    Only ``python -m usvote.clerk`` may import the fetch/verify stage, and only it and
    that stage may import the corpus-directory config. The scan is **one hop**, not a
    transitive closure: the one way round it, importing the command module itself, is
    closed by :func:`test_nothing_imports_the_clerk_command`, and relative imports,
    which :func:`imports` does not resolve, by
    :func:`test_no_module_under_usvote_uses_a_relative_import`. It survives E17-S14
    wiring the Clerk's *transcription* load into the warehouse.
    """
    importers = _importers(module)
    allowed = _CORPUS_IMPORTERS[module]
    assert importers & allowed, (
        f"no allowed importer of {module} found — the guard would pass vacuously"
    )
    assert importers <= allowed, (
        f"only {sorted(allowed)} may import {module} (D138 (e)); also: "
        f"{sorted(importers - allowed)}"
    )


def test_nothing_imports_the_clerk_command() -> None:
    """``usvote.clerk.__main__`` reaches the fetch stage, so importing it would bypass
    the one-hop guard above. Nothing under ``usvote/`` may."""
    assert _importers("usvote.clerk.__main__") == set()


@pytest.mark.parametrize(
    ("line", "module"),
    [
        ("from usvote.clerk import scrape", "usvote.clerk.scrape"),
        ("from usvote.clerk.scrape import verify_clerk_corpus", "usvote.clerk.scrape"),
        ("import usvote.clerk.scrape", "usvote.clerk.scrape"),
        ("from usvote.clerk import config", "usvote.clerk.config"),
        ("from usvote.clerk import __main__", "usvote.clerk.__main__"),
        ("from usvote.clerk.__main__ import main", "usvote.clerk.__main__"),
    ],
)
def test_the_corpus_guards_see_every_spelling(line: str, module: str) -> None:
    """Non-vacuity for the two guards above, including the empty allow-list one."""
    assert imports(line, module)


def _relative_imports(source: str) -> list[str]:
    return [
        ast.unparse(node)
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.ImportFrom) and node.level > 0
    ]


def test_no_module_under_usvote_uses_a_relative_import() -> None:
    """:func:`imports` matches absolute dotted names only, so a relative import would
    walk past every guard in this file that uses it. The package has none; keep it so."""
    offenders = sorted(
        f"{py.relative_to(PKG_ROOT).as_posix()}: {imp}"
        for py in _all_package_modules()
        for imp in _relative_imports(py.read_text())
    )
    assert not offenders, f"use absolute imports under usvote/: {offenders}"


def test_the_relative_import_scan_sees_both_forms() -> None:
    """Non-vacuity for the scan above."""
    assert _relative_imports("from . import scrape\n")
    assert _relative_imports("from .scrape import verify_clerk_corpus\n")
    assert not _relative_imports("from usvote.clerk import scrape\n")


def test_the_corpus_variable_is_named_in_code_only_by_the_clerk_config() -> None:
    """D138 (e), the literal half: no module spells the variable to read it directly."""
    naming = sorted(
        py.relative_to(PKG_ROOT).as_posix()
        for py in _all_package_modules()
        if CLERK_CORPUS_DIR_VAR in code_only(py.read_text())
    )
    assert naming == ["clerk/config.py"], naming


#: What a CI workflow would have to name to reach the Clerk PDF corpus. The scanned-
#: edition reading aid (#819) reads a pinned PDF by path, and D151 (3) keeps it out of
#: every CI job.
_CI_CORPUS_NEEDLES = (
    CLERK_CORPUS_DIR_VAR,
    "usvote.clerk corpus",
    "usvote.clerk verify",
    "clerk_scan_read",
)


def _ci_corpus_hits(text: str) -> list[str]:
    return [needle for needle in _CI_CORPUS_NEEDLES if needle in text]


def test_no_ci_workflow_reaches_the_clerk_corpus() -> None:
    """D138 (e) and #763's AC: no CI job requires the PDF corpus."""
    workflows = sorted((REPO_ROOT / ".github" / "workflows").glob("*.y*ml"))
    assert workflows, "found no CI workflows — the guard would pass vacuously"
    offenders = sorted(
        f"{wf.name}: {needle}"
        for wf in workflows
        for needle in _ci_corpus_hits(wf.read_text(encoding="utf-8"))
    )
    assert not offenders, f"no CI job may reach the Clerk PDF corpus: {offenders}"


@pytest.mark.parametrize(
    "text",
    [
        "run: uv run python -m usvote.clerk corpus",
        "env:\n  USVOTE_CLERK_CORPUS_DIR: /x",
        "run: uv run python -m usvote.clerk verify",
        "run: uv run python scripts/clerk_scan_read.py render --year 1980",
    ],
)
def test_the_ci_corpus_scan_sees_each_way_in(text: str) -> None:
    """Non-vacuity for the workflow scan above: each needle is found."""
    assert _ci_corpus_hits(text)


def test_the_ci_corpus_scan_passes_an_ordinary_job() -> None:
    assert _ci_corpus_hits("run: uv run pytest") == []
