import textwrap
from pathlib import Path

import pytest

from claude_code_subagents.lint import lint_paths


@pytest.fixture
def write(tmp_path):
    def _write(name: str, text: str) -> Path:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text).lstrip("\n"), encoding="utf-8")
        return path

    return _write


@pytest.fixture
def lint():
    def _lint(*paths, **kw):
        diags, _ = lint_paths(list(paths), **kw)
        return diags

    return _lint


def codes(diags):
    return sorted(d.code for d in diags)
