"""This module provides classes to Mock the core components of the docutils.RSTParser,
the key difference being that nested parsing treats the text as Markdown not rST.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

from docutils import frontend, nodes
from docutils.parsers.rst import Directive, DirectiveError
from docutils.parsers.rst import Parser as RSTParser
from docutils.parsers.rst.directives.misc import Include
from docutils.parsers.rst.states import Body, Inliner, RSTStateMachine
from docutils.statemachine import StringList
from docutils.utils import new_document, unescape
from markdown_it.rules_inline import StateInline

from .parsers.directives import MarkupError, is_option_line, parse_directive_text

if TYPE_CHECKING:
    from .mdit_to_docutils.base import DocutilsRenderer


_PRESERVE_LINE_EDGE_WHITESPACE = "myst_preserve_line_edge_whitespace"
_PRESERVE_NEWLINE_RULE = "myst_preserve_newline"


def _preserve_newline(state: StateInline, silent: bool) -> bool:
    """Render a newline without consuming adjacent whitespace."""
    if not state.env.get(_PRESERVE_LINE_EDGE_WHITESPACE):
        return False
    if state.src[state.pos] != "\n":
        return False
    if not silent:
        state.push("softbreak", "br", 0)
    state.pos += 1
    return True


class MockingError(Exception):
    """An exception to signal an error during mocking of docutils components."""


class MockInliner:
    """A mock version of `docutils.parsers.rst.states.Inliner`.

    This is parsed to role functions.
    """

    def __init__(self, renderer: DocutilsRenderer):
        """Initialize the mock inliner."""
        self._renderer = renderer
        if _PRESERVE_NEWLINE_RULE not in renderer.md.inline.ruler.get_all_rules():
            renderer.md.inline.ruler.before(
                "newline", _PRESERVE_NEWLINE_RULE, _preserve_newline
            )
        # here we mock that the `parse` method has already been called
        # which is where these attributes are set (via the RST state Memo)
        self.document = renderer.document
        self.reporter = renderer.document.reporter
        self.language = renderer.language_module_rst
        self.parent = renderer.current_node

        if not hasattr(self.reporter, "get_source_and_line"):
            # In docutils this is set by `RSTState.runtime_init`
            self.reporter.get_source_and_line = lambda li: (self.document["source"], li)

        self.rfc_url = "rfc%d.html"

    def problematic(
        self, text: str, rawsource: str, message: nodes.system_message
    ) -> nodes.problematic:
        """Record a system message from parsing."""
        msgid = self.document.set_id(message, self.parent)
        problematic = nodes.problematic(rawsource, text, refid=msgid)
        prbid = self.document.set_id(problematic)
        message.add_backref(prbid)
        return problematic

    def parse(
        self,
        text: str,
        lineno: int,
        memo: Any,
        parent: nodes.Node,
        *,
        preserve_edge_whitespace: bool = False,
    ) -> tuple[list[nodes.Node], list[nodes.system_message]]:
        """Parse the text and return a list of nodes."""
        # note the only place this is normally called,
        # is by `RSTState.inline_text`, or in directives: `self.state.inline_text`,
        # and there the state parses its own parent
        # self.reporter = memo.reporter
        # self.document = memo.document
        # self.language = memo.language
        previous_preserve = self._renderer.md_env.get(_PRESERVE_LINE_EDGE_WHITESPACE)
        if preserve_edge_whitespace:
            self._renderer.md_env[_PRESERVE_LINE_EDGE_WHITESPACE] = True
        try:
            with self._renderer.current_node_context(parent):
                # the parent is never actually appended to though,
                # so we make a temporary parent to parse into
                container = nodes.Element()
                with self._renderer.current_node_context(container):
                    self._renderer.nested_render_text(text, lineno, inline=True)
        finally:
            if previous_preserve is None:
                self._renderer.md_env.pop(_PRESERVE_LINE_EDGE_WHITESPACE, None)
            else:
                self._renderer.md_env[_PRESERVE_LINE_EDGE_WHITESPACE] = (
                    previous_preserve
                )

        return container.children, []

    def __getattr__(self, name: str):
        """This method is only be called if the attribute requested has not
        been defined. Defined attributes will not be overridden.
        """
        # TODO use document.reporter mechanism?
        if hasattr(Inliner, name):
            msg = f"{type(self).__name__} has not yet implemented attribute '{name}'"
            raise MockingError(msg).with_traceback(sys.exc_info()[2])
        msg = f"{type(self).__name__} has no attribute {name}"
        raise MockingError(msg).with_traceback(sys.exc_info()[2])


class MockState:
    """A mock version of `docutils.parsers.rst.states.RSTState`.

    This is parsed to the `Directives.run()` method,
    so that they may run nested parses on their content that will be parsed as markdown,
    rather than RST.
    """

    def __init__(
        self,
        renderer: DocutilsRenderer,
        state_machine: MockStateMachine,
        lineno: int,
        *,
        preserve_inline_edge_whitespace: bool = False,
    ):
        self._renderer = renderer
        self._lineno = lineno
        self._preserve_inline_edge_whitespace = preserve_inline_edge_whitespace
        self.document = renderer.document
        self.reporter = renderer.document.reporter
        self.state_machine = state_machine
        self.inliner = MockInliner(renderer)

        class Struct:
            document = self.document
            reporter = self.document.reporter
            language = renderer.language_module_rst
            title_styles: list[str] = []
            section_level = max(renderer._level_to_section)
            section_bubble_up_kludge = False
            inliner = self.inliner

        self.memo = Struct

    def parse_directive_block(
        self,
        content: StringList,
        line_offset: int,
        directive: type[Directive],
        option_presets: dict[str, Any],
    ) -> tuple[list[str], dict[str, Any], StringList, int]:
        """Parse the full directive text

        :raises MarkupError: for errors in parsing the directive
        :returns: (arguments, options, content, content_offset)
        """
        # note this is essentially only used by the docutils `role` directive
        if option_presets:
            raise MockingError("parse_directive_block: option_presets not implemented")
        # TODO should argument_str always be ""?
        parsed = parse_directive_text(directive, "", "\n".join(content))
        if parsed.warnings:
            raise MarkupError(",".join(w.msg for w in parsed.warnings))
        return (
            parsed.arguments,
            parsed.options,
            StringList(parsed.body, source=content.source),
            line_offset + parsed.body_offset,
        )

    def nested_parse(
        self,
        block: StringList,
        input_offset: int,
        node: nodes.Element,
        match_titles: bool = False,
        state_machine_class=None,
        state_machine_kwargs=None,
    ) -> None:
        """Perform a nested parse of the input block, with ``node`` as the parent.

        :param block: The block of lines to parse.
        :param input_offset: The offset of the first line of block,
            to the starting line of the state (i.e. directive).
        :param node: The parent node to attach the parsed content to.
        :param match_titles: Whether to to allow the parsing of headings
            (normally this is false,
            since nested heading would break the document structure)
        """
        sm_match_titles = self.state_machine.match_titles
        with self._renderer.current_node_context(node):
            self._renderer.nested_render_text(
                "\n".join(block),
                self._lineno + input_offset,
                temp_root_node=node if match_titles else None,
            )
        self.state_machine.match_titles = sm_match_titles

    def parse_target(self, block, block_text, lineno: int):
        """
        Taken from https://github.com/docutils-mirror/docutils/blob/e88c5fb08d5cdfa8b4ac1020dd6f7177778d5990/docutils/parsers/rst/states.py#L1927
        """
        # Commenting out this code because it only applies to rST
        # if block and block[-1].strip()[-1:] == "_":  # possible indirect target
        #     reference = " ".join([line.strip() for line in block])
        #     refname = self.is_reference(reference)
        #     if refname:
        #         return "refname", refname
        reference = "".join(["".join(line.split()) for line in block])
        return "refuri", unescape(reference)

    def inline_text(
        self, text: str, lineno: int
    ) -> tuple[list[nodes.Element], list[nodes.Element]]:
        """Parse text with only inline rules.

        :returns: (list of nodes, list of messages)
        """
        return self.inliner.parse(
            text,
            lineno,
            self.memo,
            self._renderer.current_node,
            preserve_edge_whitespace=self._preserve_inline_edge_whitespace,
        )

    # U+2014 is an em-dash:
    attribution_pattern = re.compile("^((?:---?(?!-)|\u2014) *)(.+)")
    # the opening (or closing) line of a code or directive fence
    _fence_pattern = re.compile("^ {0,3}(`{3,}|~{3,}|:{3,})")
    # the opening line of a list item: its indent, marker and the spaces after it
    _list_item_pattern = re.compile("^( *)([-*+]|[0-9]{1,9}[.)])( +)\\S")

    def block_quote(self, lines: list[str], line_offset: int) -> list[nodes.Element]:
        """Parse a block quote, which is a block of text,
        followed by an (optional) attribution.

        ::

           No matter where you go, there you are.

           -- Buckaroo Banzai

        As docutils' ``Body.block_quote``, each attribution ends one block quote,
        and the lines after it start the next one, so no line is dropped.
        """
        elements: list[nodes.Element] = []
        while lines:
            (
                blockquote_lines,
                attribution_lines,
                attribution_offset,
                lines,
                new_line_offset,
            ) = self.split_attribution(lines, line_offset)
            blockquote = nodes.block_quote()
            self.nested_parse(blockquote_lines, line_offset, blockquote)
            elements.append(blockquote)
            if attribution_lines:
                attribution_text = "\n".join(attribution_lines)
                lineno = self._lineno + line_offset + (attribution_offset or 0)
                textnodes, messages = self.inline_text(attribution_text, lineno)
                attribution = nodes.attribution(attribution_text, "", *textnodes)
                (
                    attribution.source,
                    attribution.line,
                ) = self.state_machine.get_source_and_line(lineno)
                blockquote += attribution
                elements += messages
            line_offset = new_line_offset
            # as docutils, skip the blank lines that start the remainder
            while lines and not lines[0].strip():
                lines = lines[1:]
                line_offset += 1
        return elements

    def split_attribution(
        self, lines: list[str], line_offset: int
    ) -> tuple[list[str], list[str], int | None, list[str], int]:
        """Split off the first attribution of a block quote's lines,
        as docutils' ``Body.split_attribution`` does.

        The first line after a blank line, following some body, that begins
        with a dash marker starts an attribution; its continuation lines run to
        the next blank line and must share one indent (which may be none).
        A line inside a code or directive fence never starts an attribution.

        :returns: (blockquote lines, attribution lines, attribution offset,
            remaining lines, line offset of the remaining lines)
        """
        blank: int | None = None
        nonblank_seen = False
        # the open fence's marker run, and the indent a line needs to stay in
        # its container (a fence left open closes with its list item)
        fence: str | None = None
        fence_container = 0
        colon_fence = "colon_fence" in self._renderer.md_config.enable_extensions
        for i, line in enumerate(lines):
            fence_match = self._fence_pattern.match(line)
            if fence_match and fence_match.group(1)[0] == ":" and not colon_fence:
                fence_match = None
            indent = len(line) - len(line.lstrip(" "))
            if fence is not None and line.strip() and indent < fence_container:
                fence = None
            if fence is not None:
                if not line.strip():
                    blank = i
                    continue
                if (
                    fence_match
                    and fence_match.group(1)[0] == fence[0]
                    and len(fence_match.group(1)) >= len(fence)
                    and not line.strip().strip(fence[0])
                ):
                    fence = None
                nonblank_seen = True
                continue
            if not line.strip():
                blank = i
                continue
            if fence_match:
                fence = fence_match.group(1)
                fence_container = self._list_item_content_indent(lines, i, indent)
                nonblank_seen = True
                continue
            if nonblank_seen and blank == i - 1:
                match = self.attribution_pattern.match(line)
                if match:
                    attribution_end, at_indent = self.check_attribution(lines, i)
                    if attribution_end:
                        attribution_lines = [match.group(2)] + [
                            a_line[at_indent:]
                            for a_line in lines[i + 1 : attribution_end]
                        ]
                        return (
                            lines[:i],
                            attribution_lines,
                            i,
                            lines[attribution_end:],
                            line_offset + attribution_end,
                        )
            nonblank_seen = True
        return lines, [], None, [], line_offset + len(lines)

    def _list_item_content_indent(
        self, lines: list[str], index: int, indent: int
    ) -> int:
        """The content indent of the list item the line at ``index`` sits in,
        or 0 when it sits at the quote's own level.
        """
        for line in reversed(lines[:index]):
            if line.strip() and len(line) - len(line.lstrip(" ")) < indent:
                match = self._list_item_pattern.match(line)
                if not match:
                    return 0
                spaces = len(match.group(3))
                content = (
                    len(match.group(1))
                    + len(match.group(2))
                    + (1 if spaces > 4 else spaces)
                )
                return content if content <= indent else 0
        return 0

    def check_attribution(
        self, lines: list[str], attribution_start: int
    ) -> tuple[int | None, int | None]:
        """Check the attribution shape, as docutils' ``Body.check_attribution``:
        the continuation lines must share one indent.

        :returns: (index of the line after the attribution, indent),
            or (None, None) for a bad shape
        """
        indent = None
        i = attribution_start + 1
        for i in range(attribution_start + 1, len(lines)):
            line = lines[i].rstrip()
            if not line:
                break
            if indent is None:
                indent = len(line) - len(line.lstrip())
            elif len(line) - len(line.lstrip()) != indent:
                return None, None  # bad shape; not an attribution
        else:
            # return index of line after last attribution line:
            i += 1
        return i, (indent or 0)

    def build_table(self, tabledata, tableline, stub_columns: int = 0, widths=None):
        return Body.build_table(self, tabledata, tableline, stub_columns, widths)

    def build_table_row(self, rowdata, tableline):
        return Body.build_table_row(self, rowdata, tableline)

    def nest_line_block_lines(self, block: nodes.line_block):
        """Modify the line block element in-place, to nest line block segments.

        Line nodes are placed into child line block containers, based on their indentation.
        """
        for index in range(1, len(block)):
            if getattr(block[index], "indent", None) is None:
                block[index].indent = block[index - 1].indent
        self._nest_line_block_segment(block)

    def _nest_line_block_segment(self, block: nodes.line_block):
        indents = [item.indent for item in block]
        least = min(indents)
        new_items = []
        new_block = nodes.line_block()
        for item in block:
            if item.indent > least:
                new_block.append(item)
            else:
                if len(new_block):
                    self._nest_line_block_segment(new_block)
                    new_items.append(new_block)
                    new_block = nodes.line_block()
                new_items.append(item)
        if len(new_block):
            self._nest_line_block_segment(new_block)
            new_items.append(new_block)
        block[:] = new_items

    def __getattr__(self, name: str):
        """This method is only be called if the attribute requested has not
        been defined. Defined attributes will not be overridden.
        """
        cls = type(self).__name__
        msg = (
            f"{cls} has not yet implemented attribute '{name}'. "
            "You can parse RST directly via the `{{eval-rst}}` directive: "
            "https://myst-parser.readthedocs.io/en/latest/syntax/syntax.html#how-directives-parse-content"
            if hasattr(Body, name)
            else f"{cls} has no attribute '{name}'"
        )
        raise MockingError(msg).with_traceback(sys.exc_info()[2])


class MockTableState(MockState):
    """A mock state for the docutils ``table`` directive,
    whose caption may wrap onto the lines directly after the opening line.

    MyST takes a directive's argument from its opening line only,
    so the rest of a hard-wrapped caption is parsed as a paragraph before the table,
    and the directive fails with "exactly one table expected".
    The body is parsed exactly as by `MockState`, and is only changed in that case:
    when it parses to a paragraph that starts on its first line,
    followed by a table (system messages aside),
    the paragraph is taken out (so the directive gets its one table),
    and `add_caption_continuation` then adds its content to the table's caption.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._caption_continuation: nodes.paragraph | None = None
        self._caption_messages: list[nodes.Element] = []

    def nested_parse(
        self,
        block: StringList,
        input_offset: int,
        node: nodes.Element,
        match_titles: bool = False,
        state_machine_class=None,
        state_machine_kwargs=None,
    ) -> None:
        super().nested_parse(
            block,
            input_offset,
            node,
            match_titles,
            state_machine_class,
            state_machine_kwargs,
        )
        messages = [c for c in node.children if isinstance(c, nodes.system_message)]
        blocks = [c for c in node.children if not isinstance(c, nodes.system_message)]
        if not (
            len(blocks) == 2
            and isinstance(blocks[0], nodes.paragraph)
            and isinstance(blocks[1], nodes.table)
        ):
            return
        paragraph, table = blocks
        first_line = self._lineno + input_offset + 1
        if paragraph.line != first_line:
            return
        # options go before the caption's continuation: an option line in it
        # would be silently lost in the caption
        if any(is_option_line(line) for line in paragraph.rawsource.splitlines()):
            return
        self._caption_continuation = paragraph
        self._caption_messages = messages
        node[:] = [table]

    def add_caption_continuation(
        self, directive: Directive, result: list[nodes.Node]
    ) -> list[nodes.Node]:
        """Add the wrapped caption's continuation to the table's caption.

        :param directive: The table directive that was run with this state
        :param result: The nodes returned by the directive
        :returns: The nodes to output
        """
        paragraph = self._caption_continuation
        if paragraph is None or not result or not isinstance(result[0], nodes.table):
            return result
        table = result[0]
        continuation = paragraph.children[:]
        paragraph.children = []
        if directive.arguments and table.children and isinstance(table[0], nodes.title):
            # the caption from the opening line, joined to its continuation by a space
            title = table[0]
            title.rawsource = f"{title.rawsource} {paragraph.rawsource}"
            if (
                title.children
                and isinstance(title[-1], nodes.Text)
                and continuation
                and isinstance(continuation[0], nodes.Text)
            ):
                title[-1] = nodes.Text(f"{title[-1]!s} {continuation.pop(0)!s}")
            else:
                title += nodes.Text(" ")
        else:
            title = nodes.title(paragraph.rawsource, "")
            title.source, title.line = self.state_machine.get_source_and_line(
                directive.lineno
            )
            table.insert(0, title)
        title.extend(continuation)
        return [*result, *self._caption_messages]


class MockStateMachine:
    """A mock version of `docutils.parsers.rst.states.RSTStateMachine`.

    This is parsed to the `Directives.run()` method.
    """

    def __init__(self, renderer: DocutilsRenderer, lineno: int):
        self._renderer = renderer
        self._lineno = lineno
        self.document = renderer.document
        self.language = renderer.language_module_rst
        self.reporter = self.document.reporter
        self.node: nodes.Element = renderer.current_node
        self.match_titles: bool = True

    def get_source(self, lineno: int | None = None):
        """Return document source path."""
        return self.document["source"]

    def get_source_and_line(self, lineno: int | None = None):
        """Return (source path, line) tuple for current or given line number."""
        return self.document["source"], lineno or self._lineno

    def __getattr__(self, name: str):
        """This method is only be called if the attribute requested has not
        been defined. Defined attributes will not be overridden.
        """
        if hasattr(RSTStateMachine, name):
            msg = f"{type(self).__name__} has not yet implemented attribute '{name}'"
            raise MockingError(msg).with_traceback(sys.exc_info()[2])
        msg = f"{type(self).__name__} has no attribute {name}"
        raise MockingError(msg).with_traceback(sys.exc_info()[2])


class MockIncludeDirective:
    """This directive uses a lot of statemachine logic that is not yet mocked.
    Therefore, we treat it as a special case (at least for now).

    See:
    https://docutils.sourceforge.io/docs/ref/rst/directives.html#including-an-external-document-fragment
    """

    def __init__(
        self,
        renderer: DocutilsRenderer,
        name: str,
        klass: type[Include],
        arguments: list[str],
        options: dict[str, Any],
        body: list[str],
        lineno: int,
    ):
        self.renderer = renderer
        self.document = renderer.document
        self.name = name
        self.klass = klass
        self.arguments = arguments
        self.options = options
        self.body = body
        self.lineno = lineno

    def run(self) -> list[nodes.Element]:
        from docutils.parsers.rst.directives.body import CodeBlock
        from docutils.utils.code_analyzer import NumberLines

        if not self.document.settings.file_insertion_enabled:
            raise DirectiveError(2, f'Directive "{self.name}" disabled.')

        source_dir = Path(self.document["source"]).absolute().parent
        include_arg = "".join([s.strip() for s in self.arguments[0].splitlines()])

        if include_arg.startswith("<") and include_arg.endswith(">"):
            # # docutils "standard" includes
            path = Path(self.klass.standard_include_path).joinpath(include_arg[1:-1])
        else:
            # if using sphinx interpret absolute paths "correctly",
            # i.e. relative to source directory
            try:
                sphinx_env = self.document.settings.env
            except AttributeError:
                pass
            else:
                _, include_arg = sphinx_env.relfn2path(self.arguments[0])
                sphinx_env.note_included(include_arg)
            path = Path(include_arg)
        path = source_dir.joinpath(path)
        # this ensures that the parent file is rebuilt if the included file changes
        self.document.settings.record_dependencies.add(str(path))

        # read file
        encoding = self.options.get("encoding", self.document.settings.input_encoding)
        error_handler = self.document.settings.input_encoding_error_handler
        # tab_width = self.options.get("tab-width", self.document.settings.tab_width)
        try:
            file_content = path.read_text(encoding=encoding, errors=error_handler)
        except FileNotFoundError as error:
            raise DirectiveError(
                4, f'Directive "{self.name}": file not found: {str(path)!r}'
            ) from error
        except Exception as error:
            raise DirectiveError(
                4, f'Directive "{self.name}": error reading file: {path}\n{error}.'
            ) from error

        if self.renderer.sphinx_env is not None:
            # Emit the "include-read" event
            # see: https://github.com/sphinx-doc/sphinx/commit/ff18318613db56d0000db47e5c8f0140556cef0c
            arg = [file_content]
            relative_path = Path(
                os.path.relpath(path, start=self.renderer.sphinx_env.srcdir)
            )
            parent_docname = Path(self.renderer.document["source"]).stem
            self.renderer.sphinx_env.app.events.emit(
                "include-read",
                relative_path,
                parent_docname,
                arg,
            )
            file_content = arg[0]

        # get required section of text
        startline = self.options.get("start-line", None)
        endline = self.options.get("end-line", None)
        if startline is not None and startline < 0:
            # resolve to the actual 0-based line, for source-line reporting
            # (slicing semantics are unchanged by this)
            startline = max(0, len(file_content.splitlines()) + startline)
        file_content = "\n".join(file_content.splitlines()[startline:endline])
        startline = startline or 0
        for split_on_type in ["start-after", "end-before"]:
            split_on = self.options.get(split_on_type, None)
            if not split_on:
                continue
            split_index = file_content.find(split_on)
            if split_index < 0:
                raise DirectiveError(
                    4,
                    f'Directive "{self.name}"; option "{split_on_type}": text not found "{split_on}".',
                )
            if split_on_type == "start-after":
                # advance by the number of *lines* removed, so that
                # source-line reporting stays aligned
                startline += file_content.count("\n", 0, split_index + len(split_on))
                file_content = file_content[split_index + len(split_on) :]
            else:
                file_content = file_content[:split_index]

        if "literal" in self.options:
            literal_block = nodes.literal_block(
                file_content, source=str(path), classes=self.options.get("class", [])
            )
            # docutils sets this to the ``start-line`` option (or 0) + 1
            literal_block.line = (self.options.get("start-line") or 0) + 1
            self.add_name(literal_block)
            if "number-lines" in self.options:
                # note starting in docutils 0.22 this option is now an integer instead of a string, see: https://github.com/live-clones/docutils/commit/f39ac1413e56a330c8fea6e0d080fed0ff2b8483
                if self.options["number-lines"] is None:
                    startline = 1
                elif isinstance(self.options["number-lines"], int):
                    startline = self.options["number-lines"]
                else:
                    try:
                        startline = int(self.options["number-lines"] or 1)
                    except ValueError as err:
                        raise DirectiveError(
                            3, ":number-lines: with non-integer start value"
                        ) from err
                endline = startline + len(file_content.splitlines())
                file_content = file_content.removesuffix("\n")
                tokens = NumberLines([([], file_content)], startline, endline)
                for classes, value in tokens:
                    if classes:
                        literal_block += nodes.inline(value, value, classes=classes)
                    else:
                        literal_block += nodes.Text(value)
            else:
                literal_block += nodes.Text(file_content)
            return [literal_block]
        if "code" in self.options:
            self.options["source"] = str(path)
            state_machine = MockStateMachine(self.renderer, self.lineno)
            state = MockState(self.renderer, state_machine, self.lineno)
            codeblock = CodeBlock(
                name=self.name,
                arguments=[self.options.pop("code")],
                options=self.options,
                content=file_content.splitlines(),
                lineno=self.lineno,
                content_offset=0,
                block_text=file_content,
                state=state,
                state_machine=state_machine,
            )
            return codeblock.run()
        if "parser" in self.options:
            return self._custom_parse(file_content, path)

        # Here we perform a nested render, but temporarily setup the document/reporter
        # with the correct document path and lineno for the included file.
        source = self.renderer.document["source"]
        rsource = self.renderer.reporter.source
        line_func = getattr(self.renderer.reporter, "get_source_and_line", None)
        try:
            self.renderer.document["source"] = str(path)
            self.renderer.reporter.source = str(path)
            self.renderer.reporter.get_source_and_line = lambda li: (str(path), li)
            if "relative-images" in self.options:
                self.renderer.md_env["relative-images"] = os.path.relpath(
                    path.parent, source_dir
                )
            if "relative-docs" in self.options:
                self.renderer.md_env["relative-docs"] = (
                    self.options["relative-docs"],
                    source_dir,
                    path.parent,
                )
            # ``nested_render_text`` expects the 0-based source line of the
            # first line of the text (the final 0-based to 1-based conversion
            # happens in ``_render_tokens``), which is exactly ``startline``
            self.renderer.nested_render_text(
                file_content,
                startline,
                heading_offset=self.options.get("heading-offset", 0),
            )
        finally:
            self.renderer.document["source"] = source
            self.renderer.reporter.source = rsource
            self.renderer.md_env.pop("relative-images", None)
            self.renderer.md_env.pop("relative-docs", None)
            if line_func is not None:
                self.renderer.reporter.get_source_and_line = line_func
            else:
                del self.renderer.reporter.get_source_and_line
        return []

    def _custom_parse(self, text: str, path: Path) -> list[nodes.Element]:
        """Parse the included text with the parser given by the ``parser`` option.

        As for the docutils ``include`` directive, the text is parsed into a new
        (dummy) document, the parser's default transforms are applied,
        and the resulting child nodes are returned.
        """
        parser = self.options["parser"]()
        settings = frontend.get_default_settings(parser)
        # update with the current document settings
        for key, value in self.document.settings.__dict__.items():
            setattr(settings, key, value)
        document = new_document(str(path), settings)
        document.include_log = getattr(self.document, "include_log", [])
        document.ids = self.document.ids
        document.nameids = self.document.nameids
        document.nametypes = self.document.nametypes
        parser.parse(text, document)
        self.document.parse_messages.extend(document.parse_messages)
        # clean up doctree and complete parsing
        document.transformer.populate_from_components((parser,))
        document.transformer.apply_transforms()
        self.document.transform_messages.extend(document.transform_messages)
        return document.children

    def add_name(self, node: nodes.Element):
        """Append self.options['name'] to node['names'] if it exists.

        Also normalize the name string and register it as explicit target.
        """
        if "name" in self.options:
            name = nodes.fully_normalize_name(self.options.pop("name"))
            if "name" in node:
                del node["name"]
            node["names"].append(name)
            self.renderer.document.note_explicit_target(node, node)


class MockRSTParser(RSTParser):
    """RSTParser which avoids a negative side effect."""

    def parse(self, inputstring: str, document: nodes.document):
        """Parse the input to populate the document AST."""
        from docutils.parsers.rst import roles

        should_restore = False
        if "" in roles._roles:
            should_restore = True
            blankrole = roles._roles[""]

        super().parse(inputstring, document)

        if should_restore:
            roles._roles[""] = blankrole
