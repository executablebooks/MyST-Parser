"""Tests for the internal ``myst_parser._docs`` module."""

import importlib
import sys

import pytest

import myst_parser


def test_mystlexer_without_sphinx_syntax_example(monkeypatch: pytest.MonkeyPatch):
    """``MystLexer`` is importable without the ``rtd`` extra (#1255).

    ``sphinx-syntax-example`` is only needed for the documentation's
    ``syntax-example`` directive, which lives in ``docs/conf.py``.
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
    finally:
        # do not leave a module imported under the patched sys.modules behind
        sys.modules.pop("myst_parser._docs", None)
