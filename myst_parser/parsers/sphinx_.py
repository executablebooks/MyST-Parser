"""MyST Markdown parser for sphinx."""

from __future__ import annotations

import re
from typing import Any

from docutils import nodes
from docutils.parsers.rst import Parser as RstParser
from sphinx.parsers import Parser as SphinxParser
from sphinx.util import logging

from myst_parser.config.main import (
    MdParserConfig,
    TopmatterReadError,
    merge_file_level,
    read_topmatter,
)
from myst_parser.mdit_to_docutils.sphinx_ import SphinxRenderer
from myst_parser.mdit_to_docutils.transforms import (
    AddSlugIds,
    CollectFootnotes,
    PrioritiseExplicitIds,
    ResolveAnchorIds,
    ResolveSectionRefs,
    SortFootnotes,
)
from myst_parser.parsers.mdit import create_md_parser
from myst_parser.warnings_ import create_warning

SPHINX_LOGGER = logging.getLogger(__name__)

RE_TRANSLATED_TITLE = re.compile(r".+\n=+", re.DOTALL)
"""Matches the snippet of a translated title, which sphinx underlines."""


class MystParser(SphinxParser):
    """Sphinx parser for Markedly Structured Text (MyST)."""

    supported: tuple[str, ...] = ("md", "markdown", "myst")
    """Aliases this parser supports."""

    settings_spec = RstParser.settings_spec
    """Runtime settings specification.

    Defines runtime settings and associated command-line options, as used by
    `docutils.frontend.OptionParser`.  This is a concatenation of tuples of:

    - Option group title (string or `None` which implies no group, just a list
      of single options).

    - Description (string or `None`).

    - A sequence of option tuples
    """

    config_section = "myst parser"
    config_section_dependencies = ("parsers",)
    translate_section_name = None

    def get_transforms(self):
        return super().get_transforms() + [
            SortFootnotes,
            CollectFootnotes,
            AddSlugIds,
            PrioritiseExplicitIds,
            ResolveAnchorIds,
            ResolveSectionRefs,
        ]

    def parse(self, inputstring: str, document: nodes.document) -> None:
        """Parse source text.

        :param inputstring: The source string to parse
        :param document: The root docutils node to add AST elements to

        """
        # get the global config
        env = document.settings.env
        global_config: MdParserConfig = env.myst_config
        config = global_config

        # sphinx's ``Locale`` transform parses each translated message as a
        # separate snippet, whose source ends with ":<translated>" and which
        # shares the settings of its page, but not the page's front matter
        is_translation = str(document["source"]).endswith(":<translated>")

        if is_translation:
            # parse the snippet with its page's file-level config, if any
            page_config = getattr(document.settings, "myst_page_config", None)
            if page_config is not None and page_config[0] == env.docname:
                config = page_config[1]
        else:
            # update the global config with the file-level config
            try:
                topmatter = read_topmatter(inputstring)
            except TopmatterReadError:
                pass  # this will be reported during the render
            else:
                if topmatter:
                    warning = lambda wtype, msg: create_warning(  # noqa: E731
                        document, msg, wtype, line=1, append_to=document
                    )
                    config = merge_file_level(config, topmatter, warning)

        parser = create_md_parser(config, SphinxRenderer)
        parser.options["document"] = document
        if is_translation and RE_TRANSLATED_TITLE.fullmatch(inputstring):
            # a title only contains inline syntax, so its start must not be read
            # as that of another block, e.g. "1. Title" as a list;
            # but the render can parse blocks, e.g. for a substitution
            md_env: dict[str, Any] = {}
            with parser.reset_rules():
                parser.block.ruler.enableOnly(["lheading", "paragraph"])
                tokens = parser.parse(inputstring, md_env)
            parser.renderer.render(tokens, parser.options, md_env)
        else:
            parser.render(inputstring)

        if not is_translation:
            # stored after the render, so that a file parsed during it
            # (an ``include`` with a ``:parser:`` option) cannot replace it;
            # with its docname, since the settings may be shared by documents
            # that another parser reads (e.g. myst-nb notebooks);
            # and only when it differs from the global config,
            # since the settings are pickled with the doctree
            document.settings.myst_page_config = (
                None if config == global_config else (env.docname, config)
            )
