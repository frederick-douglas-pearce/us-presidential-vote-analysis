"""The year-range slider's handle names (#685; WCAG 2.5.3, 2.4.6).

``app.SLIDER_NAMES_HEAD_SCRIPT`` names each handle by the slider's visible label and a
suffix from ``labels``. These tests pin what the server sends (the script, once, in
the head, after the analytics tag), the Dash markup the script relies on
(:class:`TestSliderBundle`), and that every rendered slider is one the script can name
(:class:`TestEverySliderIsNamed`). The names themselves, read from the browser's
accessibility tree on load, after a value change and after a remount, are
``tests/e2e/test_dashboard_e2e_slider_names.py``'s.
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from typing import Any

import dash
import pytest
from dash import dcc, html

from explore import app as appmod
from explore import components, labels
from tests.unit.test_dashboard_analytics import body_of
from tests.unit.test_dashboard_elections import _where, of_type
from tests.unit.test_dashboard_export import page_key, render
from tests.unit.test_dashboard_guards import PACKAGE, RUNTIME_MODULES
from tests.unit.test_dashboard_theme import HeadScripts, inner

#: dcc's installed slider chunk, the file whose markup the script relies on.
SLIDER_BUNDLE = Path(dcc.__file__).parent / "async-slider.js"

#: The six page templates that show the year-range slider (#685's issue body), an
#: independent literal.
SLIDER_PAGES = {
    "/elections",
    "/elections/majority",
    "/elections/over-time",
    "/state/<usps>",
    "/state/<usps>/elections",
    "/state/<usps>/per-capita",
}

PATHS = ["/", "/elections", "/state/GA", "/no-such-view"]


class TestHeadScript:
    @pytest.mark.parametrize("path", PATHS)
    def test_it_runs_once_in_the_head(self, path: str) -> None:
        items = HeadScripts(body_of(path)).items
        ours = [
            item for item in items if item[2] == inner(appmod.SLIDER_NAMES_HEAD_SCRIPT)
        ]
        assert len(ours) == 1, path
        assert ours[0][1], "the slider-names script is not in <head>"

    def test_it_follows_the_analytics_tag_and_precedes_the_card_tags(self) -> None:
        body = body_of("/elections")
        positions = [
            body.find(appmod.THEME_HEAD_SCRIPT),
            body.find(appmod.ANALYTICS_HEAD_SCRIPT),
            body.find(appmod.ANALYTICS_TAG),
            body.find(appmod.SLIDER_NAMES_HEAD_SCRIPT),
            body.find('<meta name="description"'),
        ]
        assert -1 not in positions and positions == sorted(positions), positions

    def test_it_names_the_handles_by_the_labels_suffixes_in_order(self) -> None:
        script = appmod.SLIDER_NAMES_HEAD_SCRIPT
        suffixes = json.dumps([labels.YEAR_SLIDER_FROM, labels.YEAR_SLIDER_TO])
        assert f"var suffixes = {suffixes};" in script
        assert f"var marker = {json.dumps(components.YEAR_SLIDER_CLASS)};" in script
        assert appmod.SLIDER_HANDLE_SUFFIXES == (", from", ", to")

    def test_the_names_read_as_the_spec_says(self) -> None:
        """The ba spec for #685: the visible label, then the suffix, nothing between."""
        names = [labels.YEARS_FILTER + s for s in appmod.SLIDER_HANDLE_SUFFIXES]
        assert names == ["Years, from", "Years, to"]

    def test_it_watches_added_nodes_and_the_name_attribute(self) -> None:
        """The attribute filter is load-bearing: Dash's thumb can write its fallback
        name on a later render, after the script has named it."""
        script = appmod.SLIDER_NAMES_HEAD_SCRIPT
        assert "new MutationObserver(name).observe(document," in script
        assert 'attributeFilter: ["aria-label"]' in script
        assert "childList: true" in script and "subtree: true" in script
        # Its own write settles: it writes only a name that differs.
        assert '!== wanted) { handles[k].setAttribute("aria-label", wanted)' in script

    def test_no_inline_script_can_close_its_own_tag(self) -> None:
        assert "</" not in inner(appmod.SLIDER_NAMES_HEAD_SCRIPT)
        for value in (*appmod.SLIDER_HANDLE_SUFFIXES, components.YEAR_SLIDER_CLASS):
            assert "<" not in value

    def test_it_has_no_try(self) -> None:
        """A throw is a page error the e2e browser guard fails on, never swallowed."""
        assert "try" not in appmod.SLIDER_NAMES_HEAD_SCRIPT


class TestSliderBundle:
    """The Dash 4.5.0 markup the script relies on. A Dash upgrade that changes it fails
    here, offline; one that lets a page name the handles fails here too, which is when
    the script goes and the prop takes its place."""

    TEXT = SLIDER_BUNDLE.read_text(encoding="utf-8")

    def test_the_id_and_the_class_sit_on_one_outer_element(self) -> None:
        assert re.search(
            r'\["dash-slider-container",(\w+)\]\.filter\(Boolean\)', self.TEXT
        )
        assert re.search(
            r'createElement\("div",\w+\(\{id:\w+,className:\w+\.join\(" "\)\}',
            self.TEXT,
        )

    def test_a_handle_is_named_by_its_own_prop_or_dashs_fallback(self) -> None:
        assert re.search(
            r'role:"slider","aria-label":(\w+)\["aria-label"\]\|\|\w+', self.TEXT
        )
        assert '["Minimum","Maximum"]' in self.TEXT

    def test_dash_passes_the_handle_no_name(self) -> None:
        """The only ``aria-label`` in the chunk is the thumb's own read of its prop:
        nothing Dash renders sets one."""
        assert self.TEXT.count("aria-label") == 2

    def test_range_slider_takes_no_aria_prop(self) -> None:
        props = dcc.RangeSlider(min=0, max=1)._prop_names
        assert [p for p in props if "aria" in p.lower()] == []


def slider_problems(tree: Any) -> list[str]:
    """Each ``RangeSlider`` in a rendered tree that the script cannot name: one without
    :data:`components.YEAR_SLIDER_CLASS`, without an id, or with no ``html.Label`` in
    the same tree whose ``htmlFor`` is its id."""
    label_targets = {getattr(n, "htmlFor", None) for n in of_type(tree, "Label")}
    problems = []
    for slider in of_type(tree, "RangeSlider"):
        sid = getattr(slider, "id", None)
        if getattr(slider, "className", None) != components.YEAR_SLIDER_CLASS:
            problems.append(f"{sid}: no {components.YEAR_SLIDER_CLASS} class")
        if not sid or sid not in label_targets:
            problems.append(f"{sid}: no label for it")
    return problems


class TestEverySliderIsNamed:
    def test_every_rendered_slider_is_marked_and_labeled(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        with_slider = set()
        for page in dash.page_registry.values():
            key = page_key(page)
            tree = render(key, monkeypatch)[0]
            assert slider_problems(tree) == [], key
            if of_type(tree, "RangeSlider"):
                with_slider.add(key)
        assert with_slider == SLIDER_PAGES

    def test_an_unmarked_or_unlabeled_slider_is_caught(self) -> None:
        good = html.Div(
            [
                html.Label("Years", htmlFor="a"),
                components.year_slider("a", 1824, 2024, (1824, 2024)),
            ]
        )
        assert slider_problems(good) == []
        unlabeled = html.Div(components.year_slider("b", 1824, 2024, (1824, 2024)))
        assert slider_problems(unlabeled) == ["b: no label for it"]
        unmarked = html.Div(
            [html.Label("Years", htmlFor="c"), dcc.RangeSlider(id="c", min=0, max=1)]
        )
        assert slider_problems(unmarked) == ["c: no year-slider class"]

    def test_year_slider_sets_the_class(self) -> None:
        slider = components.year_slider("y", 1824, 2024, (1860, 1900))
        assert getattr(slider, "className", None) == components.YEAR_SLIDER_CLASS


def range_slider_uses(source: str) -> list[str]:
    """Where ``source`` names ``RangeSlider`` in code (a name, an attribute, an import
    or a string), by top-level definition, as ``dropdown_uses`` reports a dropdown.
    Docstrings are skipped. It reads source, so ``exec``, ``eval`` and a type name
    built at runtime are not seen."""
    tree = ast.parse(source)
    docstrings = {
        id(node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
    }
    found: list[str] = []
    for stmt in tree.body:
        where = _where(stmt)
        for node in ast.walk(stmt):
            hit = (
                (
                    isinstance(node, (ast.Import, ast.ImportFrom))
                    and any(
                        "RangeSlider" in name
                        for a in node.names
                        for name in (a.name, a.asname or "")
                    )
                )
                or (isinstance(node, ast.Name) and node.id == "RangeSlider")
                or (isinstance(node, ast.Attribute) and node.attr == "RangeSlider")
                or (
                    isinstance(node, ast.Constant)
                    and isinstance(node.value, str)
                    and "RangeSlider" in node.value
                    and id(node) not in docstrings
                )
            )
            if hit and where not in found:
                found.append(where)
    return found


class TestOnlyTheHelperBuildsASlider:
    def test_only_year_slider_names_range_slider(self) -> None:
        found = {
            str(path.relative_to(PACKAGE)): refs
            for path in RUNTIME_MODULES
            if (refs := range_slider_uses(path.read_text(encoding="utf-8")))
        }
        assert found == {"components.py": ["year_slider"]}

    @pytest.mark.parametrize(
        ("source", "found"),
        [
            ("from dash import dcc\ndef f():\n    dcc.RangeSlider(id='s')\n", ["f"]),
            ("from dash.dcc import RangeSlider as R\n", ["line 1"]),
            ("from dash import dcc\nS = getattr(dcc, 'RangeSlider')\n", ["S"]),
            ('def f():\n    """Builds no RangeSlider."""\n', []),
            ("from dash import dcc\ndcc.Slider(id='s')\n", []),
        ],
    )
    def test_the_lint_catches_the_listed_ways(
        self, source: str, found: list[str]
    ) -> None:
        assert range_slider_uses(source) == found
