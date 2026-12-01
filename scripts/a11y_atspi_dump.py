"""Read Firefox's accessibility tree through AT-SPI, for ``a11y_manual.py`` (#678).

AT-SPI is the Linux accessibility interface a screen reader such as Orca reads. Its
Python binding, ``gi.repository.Atspi``, comes from the system's packages
(``python3-gi``, ``gir1.2-atspi-2.0``), not from this project's environment, so
``a11y_manual.py`` runs this script as a subprocess under the system Python
(``/usr/bin/python3 -I``). It imports only the standard library and ``gi``, and is
written for whatever Python the system ships (3.10 included): keep it that way.

Modes, each printing one JSON object on stdout::

    a11y_atspi_dump.py --check                 # gi, Atspi 2.0 and the bus
    a11y_atspi_dump.py --url URL               # the document's tree
    a11y_atspi_dump.py --url URL --focused     # the focused nodes only

A document is found by its ``DocURL`` (the AT-SPI Document interface), never by the
application's name, so another Firefox window on the desktop is never read by mistake.

Exit status 0 is a result. Statuses 2 to 5 print ``{"error": "<code>", ...}``: 2 for
``gi`` or ``Atspi`` missing (``gi-missing``), 3 for the bus not answering (``bus``), 4
for no document with that URL (``no-document``: Firefox not on the bus, or
accessibility not enabled in it), 5 for an error while walking the tree (``walk``, as
when a node goes away mid-walk). Bad arguments are argparse's own exit 2, with usage on
stderr and no JSON; ``a11y_manual.py`` always passes valid ones.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, NoReturn

KEPT_STATES = (
    "focusable",
    "focused",
    "pressed",
    "checked",
    "expanded",
    "collapsed",
    "selected",
    "has-popup",
    "invisible",
    "showing",
    "required",
    "editable",
    "read-only",
)
KEPT_ATTRIBUTES = (
    "level",
    "tag",
    "id",
    "xml-roles",
    "current",
    "haspopup",
    "valuetext",
)
DOCUMENT_ROLE = "document web"
#: How deep to look for a document under each application.
SEARCH_DEPTH = 12


def fail(code: str, status: int, **details: Any) -> NoReturn:
    print(json.dumps({"error": code, **details}))
    sys.exit(status)


def atspi() -> Any:
    try:
        import gi

        gi.require_version("Atspi", "2.0")
        from gi.repository import Atspi
    except (ImportError, ValueError) as error:
        fail("gi-missing", 2, detail=str(error).splitlines()[0] if str(error) else "")
    return Atspi


def node(api: Any, acc: Any, depth: int, maxdepth: int) -> dict[str, Any]:
    try:
        role = acc.get_role_name()
        name = acc.get_name() or ""
        states = [api.StateType(s).value_nick for s in acc.get_state_set().get_states()]
        attrs = acc.get_attributes() or {}
    except Exception as error:
        return {"error": str(error)}
    out: dict[str, Any] = {"role": role, "name": name[:200]}
    kept = [s for s in states if s in KEPT_STATES]
    if kept:
        out["states"] = kept
    for key in KEPT_ATTRIBUTES:
        if key in attrs:
            out[key] = attrs[key]
    if depth < maxdepth:
        kids = []
        for index in range(acc.get_child_count()):
            child = acc.get_child_at_index(index)
            if child is not None:
                kids.append(node(api, child, depth + 1, maxdepth))
        if kids:
            out["children"] = kids
    return out


def doc_url(api: Any, acc: Any) -> str | None:
    try:
        value = api.Document.get_document_attribute_value(acc, "DocURL")
    except Exception:
        return None
    return str(value) if value else None


def find_document(api: Any, acc: Any, url: str, depth: int) -> Any:
    try:
        role = acc.get_role_name()
    except Exception:
        return None
    if role == DOCUMENT_ROLE and doc_url(api, acc) == url:
        return acc
    if depth >= SEARCH_DEPTH:
        return None
    for index in range(acc.get_child_count()):
        child = acc.get_child_at_index(index)
        if child is None:
            continue
        found = find_document(api, child, url, depth + 1)
        if found is not None:
            return found
    return None


def focused(tree: dict[str, Any], out: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if "focused" in tree.get("states", []):
        kids = tree.get("children", [])
        out.append(
            {k: v for k, v in tree.items() if k != "children"}
            | {
                "child_names": [
                    f"{c.get('role', '')}:{c.get('name', '')}" for c in kids
                ][:12]
            }
        )
    for child in tree.get("children", []):
        focused(child, out)
    return out


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--url")
    parser.add_argument("--focused", action="store_true")
    parser.add_argument("--maxdepth", type=int, default=90)
    args = parser.parse_args(argv)
    api = atspi()
    try:
        desktop = api.get_desktop(0)
        apps = [desktop.get_child_at_index(i) for i in range(desktop.get_child_count())]
    except Exception as error:
        fail("bus", 3, detail=str(error).splitlines()[0] if str(error) else "")
    if args.check:
        print(json.dumps({"ok": True, "applications": len(apps)}))
        return
    if not args.url:
        parser.error("--url is required unless --check is given")
    try:
        for app in apps:
            if app is None:
                continue
            document = find_document(api, app, args.url, 0)
            if document is not None:
                tree = node(api, document, 0, args.maxdepth)
                result = {"focused": focused(tree, [])} if args.focused else tree
                print(json.dumps(result))
                return
        names = [a.get_name() for a in apps if a is not None]
    except Exception as error:
        fail("walk", 5, detail=str(error).splitlines()[0] if str(error) else "")
    fail("no-document", 4, applications=names)


if __name__ == "__main__":
    main()
