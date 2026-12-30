"""Child-process environment for the managed venv.

A parent shell can export ``PYTHONPATH`` pointing at another interpreter's
environment (for example a different Python version's site-packages). A
subprocess started from such a shell puts that path ahead of its own
site-packages, so the managed venv imports a mismatched C extension and dies
with ``ImportError: cannot import name 'ArgsKwargs' from
'pydantic_core._pydantic_core'``.

Every subprocess spawned by this skill therefore goes through ``child_env()``,
which drops the interpreter-injection variables. The venv additionally carries
a ``sitecustomize.py`` guard (written by ``env.py install``) for direct CLI
calls that this skill does not spawn itself.
"""
from __future__ import annotations

import os

STRIP = ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP")


def child_env(**extra: str) -> dict[str, str]:
    """os.environ minus interpreter injection, plus the given overrides."""
    env = {k: v for k, v in os.environ.items() if k not in STRIP}
    env.update(extra)
    return env
