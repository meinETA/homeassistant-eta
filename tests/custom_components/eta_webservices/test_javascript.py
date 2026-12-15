"""The JavaScript files of the integration must be valid JavaScript.

There is no Node.js in the test environment, so QuickJS (an embedded engine)
checks them:
- scripts (card, editor) are only compiled, not run, so the browser objects
  they use are not needed;
- ES modules (import/export) can only be loaded, which also runs their top
  level. That level only defines functions and classes; a module that uses
  browser objects there needs stubs here.
"""

import json
from pathlib import Path
import re

import pytest
import quickjs

COMPONENT = Path(__file__).parents[3] / "custom_components" / "eta_webservices"
JS_FILES = sorted(COMPONENT.rglob("*.js"))
_MODULE = re.compile(r"^\s*(import|export)\s", re.MULTILINE)


def _compile(source: str) -> None:
    """Raise quickjs.JSException if the source is not valid JavaScript."""
    if _MODULE.search(source):
        quickjs.Context().module(source)
    else:
        # new Function() parses the whole body, but does not run it
        quickjs.Context().eval(f"new Function({json.dumps(source)})")


def test_js_files_found() -> None:
    """The card and the entity editor are checked (guards against a wrong path)."""
    names = {path.name for path in JS_FILES}
    assert {"eta-plant-card.js", "eta-entity-editor.js"} <= names


@pytest.mark.parametrize("path", JS_FILES, ids=lambda p: str(p.relative_to(COMPONENT)))
def test_js_syntax(path: Path) -> None:
    """Every JavaScript file compiles."""
    _compile(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "source",
    [
        "const broken = (x) => { return x +; };",
        "export const broken = (x) => { return x +; };",
    ],
    ids=["script", "module"],
)
def test_syntax_error_is_found(source: str) -> None:
    """The check itself catches a broken file."""
    with pytest.raises(quickjs.JSException, match="SyntaxError"):
        _compile(source)
