"""Clerk-source configuration: resolve the local PDF corpus directory from the env.

Per-source inputs live in the subpackage's own config module, as
``USVOTE_CENSUS_CORPUS_DIR`` does in :mod:`usvote.census.config`. Importing *up* into
the source-agnostic :mod:`usvote.config` is the D006-allowed direction.

The corpus is a **verification input, not a build input** (D138 (e)): no build step,
CI job or ``python -m usvote all`` reads the PDFs; the pipeline will read the committed
transcriptions only (E17-S8, S14). So only the fetch and verify commands reach this
variable, and ``tests/unit/test_layering.py`` keeps it that way
(``test_the_corpus_variable_is_named_in_code_only_by_the_clerk_config``,
``test_only_the_corpus_commands_reach_the_clerk_corpus``).
"""

from __future__ import annotations

import os
from collections.abc import Mapping

from usvote.config import ConfigError, require_path_from_env

#: Environment variable holding the path to the local Clerk PDF corpus directory.
#: Named to sit beside ``USVOTE_CENSUS_CORPUS_DIR``. The directory lives outside the
#: repository: the PDFs are never committed (D138 (b)).
CLERK_CORPUS_DIR_VAR = "USVOTE_CLERK_CORPUS_DIR"

_UNSET_HINT = (
    "Point it at a directory outside the repository, then populate it with: "
    "python -m usvote.clerk corpus"
)


def clerk_corpus_dir_from_env(
    environ: Mapping[str, str] = os.environ, *, must_exist: bool = True
) -> str:
    """Return the Clerk corpus directory from ``USVOTE_CLERK_CORPUS_DIR``.

    Required, with no default: there is no sensible default for a machine-local data
    directory. ``must_exist=False`` is for the fetch command, which creates the
    directory; the verify command requires it to exist. ``environ`` is injectable for
    testing.
    """
    if not must_exist:
        path = environ.get(CLERK_CORPUS_DIR_VAR)
        if not path:
            raise ConfigError(f"{CLERK_CORPUS_DIR_VAR} is not set. {_UNSET_HINT}")
        return path
    return require_path_from_env(
        CLERK_CORPUS_DIR_VAR,
        environ,
        unset_hint=_UNSET_HINT,
        missing_hint="Populate it with: python -m usvote.clerk corpus",
    )
