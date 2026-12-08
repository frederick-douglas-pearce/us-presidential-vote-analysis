"""The year-range slider's handle names (#685; WCAG 2.5.3, 2.4.6).

``app.SLIDER_NAMES_HEAD_SCRIPT`` names each handle by the slider's visible label and a
suffix from ``labels``. These tests pin what the server sends (the script, once, in
the head, after the analytics tag), the Dash markup the script relies on
(:class:`TestSliderBundle`), and that every slider in each page's default render is
one the script can name (:class:`TestEverySliderIsNamed`). The names themselves, as
Playwright's role selector computes them from the DOM in Chromium, on load, after a
value change, after a remount and after a rewrite, are
``tests/e2e/test_dashboard_e2e_slider_names.py``'s.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import dash
import pytest
from dash import dcc, html

from explore import app as appmod
from explore import components, labels
from tests.unit.test_dashboard_analytics import body_of
from tests.unit.test_dashboard_elections import component_uses, of_type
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

    def test_it_embeds_the_suffixes_and_the_marker_as_written(self) -> None:
        """Literal JS text, so a change to either constant fails here."""
        script = appmod.SLIDER_NAMES_HEAD_SCRIPT
        assert 'var suffixes = [", from", ", to"];' in script
        assert 'var marker = "year-slider";' in script
        assert appmod.SLIDER_HANDLE_SUFFIXES == (", from", ", to")
        # Handle k takes suffix k; which handle is which is the e2e test's
        # (assert_named compares the two handles' values).
        assert "var wanted = text + suffixes[k];" in script

    def test_the_names_read_as_the_spec_says(self) -> None:
        """The ba spec for #685: the visible label, then the suffix, nothing between."""
        names = [labels.YEARS_FILTER + s for s in appmod.SLIDER_HANDLE_SUFFIXES]
        assert names == ["Years, from", "Years, to"]

    def test_it_watches_the_name_attribute_only(self) -> None:
        """Under Dash 4.5.0 a handle's fallback name is an ``aria-label`` change on a
        handle already in the document, on every load and remount, so the attribute
        watch names every mount (the e2e on-load and remount tests) and restores a
        rewritten name (``test_a_rewritten_name_is_restored``). No added-node watch:
        nothing needs it, so a reintroduced one must bring its own test."""
        script = appmod.SLIDER_NAMES_HEAD_SCRIPT
        assert (
            "new MutationObserver(name).observe(document, {subtree: true,"
            ' attributes: true, attributeFilter: ["aria-label"]});'
        ) in script
        assert "childList" not in script
        # Its own write settles: it writes only a name that differs.
        assert '!== wanted) { handles[k].setAttribute("aria-label", wanted)' in script

    def test_it_leaves_a_slider_whose_label_has_no_text(self) -> None:
        """Empty label text would name the handles ", from" and ", to", worse than
        Dash's names; such a slider is left as Dash renders it."""
        script = appmod.SLIDER_NAMES_HEAD_SCRIPT
        guard = " var text = label.textContent.trim(); if (!text) { continue; }"
        assert guard in script
        assert script.index(guard) < script.index("var wanted")

    def test_no_inline_script_can_close_its_own_tag(self) -> None:
        assert "</" not in inner(appmod.SLIDER_NAMES_HEAD_SCRIPT)
        for value in (*appmod.SLIDER_HANDLE_SUFFIXES, components.YEAR_SLIDER_CLASS):
            assert "<" not in value

    def test_it_has_no_try(self) -> None:
        """A throw is a page error the e2e browser guard fails on, never swallowed."""
        assert not re.search(r"\btry\b", appmod.SLIDER_NAMES_HEAD_SCRIPT)


class TestSliderBundle:
    """The Dash 4.5.0 markup the script relies on. A Dash upgrade that changes it fails
    here, offline; one that adds any prop to ``RangeSlider`` fails
    :meth:`test_range_slider_s_props_are_exactly_these`, so a way to name the handles
    cannot arrive unseen: that is when the script goes and the prop takes its place."""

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

    def test_the_handles_render_in_the_values_order_inside_the_container(
        self,
    ) -> None:
        """One thumb per entry of the slider's values, in array order, as children of
        the container's root: the script takes them in document order."""
        assert re.search(
            r"(\w+)\.map\(function\(\w+,(\w+)\)\{var \w+="
            r'"dash-slider-thumb dash-slider-thumb-"\.concat\(\2\+1\);'
            r'return \w+\(\)\.createElement\(\w+,\{key:"thumb"\+\2',
            self.TEXT,
        )

    def test_dash_passes_the_handle_no_name(self) -> None:
        """The only ``aria-label`` in the chunk is the thumb's own read of its prop:
        nothing Dash renders sets one."""
        assert self.TEXT.count("aria-label") == 2

    def test_range_slider_s_props_are_exactly_these(self) -> None:
        """A hand-written literal of Dash 4.5.0's props: none names a handle."""
        props = set(dcc.RangeSlider(min=0, max=1)._prop_names)
        assert props == {
            "allowCross",
            "allow_direct_input",
            "className",
            "componentPath",
            "count",
            "disabled",
            "dots",
            "drag_value",
            "id",
            "included",
            "marks",
            "max",
            "min",
            "persisted_props",
            "persistence",
            "persistence_type",
            "pushable",
            "reverse",
            "step",
            "tooltip",
            "updatemode",
            "value",
            "vertical",
            "verticalHeight",
        }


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
    def test_every_default_render_s_slider_is_marked_and_labeled(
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
    """Where ``source`` names ``RangeSlider`` in code: :func:`component_uses`, the
    dropdown lint's scan (#475), for ``RangeSlider``."""
    return component_uses(source, "RangeSlider")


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
