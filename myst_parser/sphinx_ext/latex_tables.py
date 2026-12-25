"""A post-transform to keep the column alignment of Markdown tables in LaTeX."""

from __future__ import annotations

from typing import Any

from docutils import nodes
from sphinx import addnodes
from sphinx.transforms.post_transforms import SphinxPostTransform

from myst_parser._compat import findall

_ALIGN_CLASSES = {"text-left": "l", "text-center": "c", "text-right": "r"}
"""The classes set by ``DocutilsRenderer.render_table_row``."""

_ALIGN_COMMANDS = {"l": r"\raggedright", "c": r"\centering", "r": r"\raggedleft"}

_LONGTABLE_ROWS = 30
"""Sphinx uses ``longtable`` for tables with more rows than this."""


class LatexTableAlignment(SphinxPostTransform):
    """Pass the alignment of table columns on to the LaTeX writer.

    Alignment is stored as a class on each cell, which the LaTeX writer ignores,
    but it does use a column specification placed before the table,
    as the ``tabularcolumns`` directive does.
    """

    default_priority = 400
    formats = ("latex",)

    def run(self, **kwargs: Any) -> None:
        for table in list(findall(self.document)(nodes.table)):
            if isinstance(table.previous_sibling(), addnodes.tabular_col_spec):
                continue  # set by the user
            alignments = _get_alignments(table)
            if not any(alignments) or len(alignments) != len(_get_widths(table)):
                continue
            spec = addnodes.tabular_col_spec()
            spec["spec"] = self._get_spec(table, alignments)
            table.parent.insert(table.parent.index(table), spec)
            if "colwidths-given" in table["classes"]:
                # the widths are now in the specification,
                # otherwise Sphinx would report that they are ignored
                table["classes"].remove("colwidths-given")

    def _get_spec(self, table: nodes.table, alignments: list[str | None]) -> str:
        """Create the column specification, otherwise matching Sphinx's default."""
        classes = table["classes"]
        columns: list[str]
        if "colwidths-given" in classes:
            widths = _get_widths(table)
            columns = [
                (rf">{{{_ALIGN_COMMANDS[align]}\arraybackslash}}" if align else "")
                + rf"\X{{{width}}}{{{sum(widths)}}}"
                for align, width in zip(alignments, widths, strict=True)
            ]
        elif (
            "longtable" in classes
            or len(list(findall(table)(nodes.row))) > _LONGTABLE_ROWS
        ):
            columns = [align or "l" for align in alignments]
        else:
            # column types of tabulary, which wrap long text
            columns = [align.upper() if align else "T" for align in alignments]

        if "booktabs" in classes or "borderless" in classes:
            sep = ""
        elif "standard" in classes:
            sep = "|"
        else:
            styles = self.config.latex_table_style
            sep = "" if "booktabs" in styles or "borderless" in styles else "|"
        return sep + sep.join(columns) + sep


def _get_widths(table: nodes.table) -> list[int]:
    """Get the relative width of each column."""
    return [int(col["colwidth"]) for col in findall(table)(nodes.colspec)]


def _get_alignments(table: nodes.table) -> list[str | None]:
    """Get the alignment of each column (l, c, r or None), from the first row."""
    row = next(iter(findall(table)(nodes.row)), None)
    if row is None:
        return []
    return [
        next((_ALIGN_CLASSES[c] for c in cell["classes"] if c in _ALIGN_CLASSES), None)
        for cell in row
    ]
