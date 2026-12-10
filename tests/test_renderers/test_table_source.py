"""Table cells inside a directive carry ``source`` and ``line``.

Sphinx's gettext builder skips text elements without a ``source``,
so table cells within e.g. ``{note}`` or ``{tab-item}`` were missing from ``.pot`` files.
"""

from docutils import nodes
from docutils.core import publish_doctree

from myst_parser.docutils_ import Parser

TABLE = "| a | b |\n|---|---|\n| c | d |"


def test_table_cell_source_in_directive():
    doctree = publish_doctree(f"```{{note}}\n{TABLE}\n```\n", parser=Parser())
    paragraphs = list(doctree.findall(lambda n: isinstance(n, nodes.paragraph)))
    assert [(p.astext(), p.source, p.line) for p in paragraphs] == [
        ("a", "<string>", 2),
        ("b", "<string>", 2),
        ("c", "<string>", 4),
        ("d", "<string>", 4),
    ]
