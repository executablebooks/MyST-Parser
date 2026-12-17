"""Tests for the internal ``myst_parser._docs`` module."""

import importlib
import sys
import types
from typing import ClassVar

import pytest

import myst_parser


def test_mystlexer_without_sphinx_syntax_example(monkeypatch: pytest.MonkeyPatch):
    """``MystLexer`` is importable without the ``rtd`` extra (#1255).

    ``sphinx-syntax-example`` is only needed for the documentation's
    ``syntax-example`` directive, not for the lexer.
    """
    # a None entry makes any import of the package raise ModuleNotFoundError
    monkeypatch.setitem(sys.modules, "sphinx_syntax_example", None)
    monkeypatch.delitem(sys.modules, "myst_parser._docs", raising=False)
    # the import below rebinds ``myst_parser._docs``; on teardown monkeypatch
    # restores the original attribute (or removes it if there was none)
    monkeypatch.setattr(myst_parser, "_docs", None, raising=False)
    try:
        module = importlib.import_module("myst_parser._docs")
        assert "myst" in module.MystLexer.aliases
        assert not hasattr(module, "SyntaxExampleDocsDirective")
    finally:
        # do not leave the module imported without the directive for other tests
        sys.modules.pop("myst_parser._docs", None)


def test_syntax_example_directive_with_sphinx_syntax_example():
    """The docs' ``syntax-example`` directive is defined when the ``rtd`` extra is installed."""
    base = pytest.importorskip("sphinx_syntax_example").SyntaxExampleDirective
    from myst_parser._docs import SyntaxExampleDocsDirective

    assert issubclass(SyntaxExampleDocsDirective, base)
    assert "alt-output" in SyntaxExampleDocsDirective.option_spec


def test_other_import_errors_propagate(monkeypatch: pytest.MonkeyPatch):
    """Only a missing ``sphinx_syntax_example`` itself is tolerated.

    A broken install, where the package is found but one of its own imports
    is missing, still raises.
    """

    class _BrokenInstall:
        @staticmethod
        def find_spec(name, path=None, target=None):
            if name == "sphinx_syntax_example":
                raise ModuleNotFoundError(
                    "No module named 'missing_dependency'", name="missing_dependency"
                )
            return None

    monkeypatch.delitem(sys.modules, "sphinx_syntax_example", raising=False)
    monkeypatch.setattr(sys, "meta_path", [_BrokenInstall(), *sys.meta_path])
    monkeypatch.delitem(sys.modules, "myst_parser._docs", raising=False)
    monkeypatch.setattr(myst_parser, "_docs", None, raising=False)
    try:
        with pytest.raises(ModuleNotFoundError) as exc_info:
            importlib.import_module("myst_parser._docs")
        assert exc_info.value.name == "missing_dependency"
    finally:
        sys.modules.pop("myst_parser._docs", None)


def test_syntax_example_directive_importable(monkeypatch: pytest.MonkeyPatch):
    """``SyntaxExampleDocsDirective`` stays importable from ``myst_parser._docs``.

    Projects import it in their own ``conf.py``, so it must not disappear.
    A stand-in package is used, so this runs without the ``rtd`` extra.
    """
    from sphinx.util.docutils import SphinxDirective

    class SyntaxExampleDirective(SphinxDirective):
        option_spec: ClassVar[dict] = {}

    fake = types.ModuleType("sphinx_syntax_example")
    fake.SyntaxExampleDirective = SyntaxExampleDirective  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "sphinx_syntax_example", fake)
    monkeypatch.delitem(sys.modules, "myst_parser._docs", raising=False)
    monkeypatch.setattr(myst_parser, "_docs", None, raising=False)
    try:
        module = importlib.import_module("myst_parser._docs")
        assert issubclass(module.SyntaxExampleDocsDirective, SyntaxExampleDirective)
        assert "alt-output" in module.SyntaxExampleDocsDirective.option_spec
    finally:
        sys.modules.pop("myst_parser._docs", None)
