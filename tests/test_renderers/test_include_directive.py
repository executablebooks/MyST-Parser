import os
from io import StringIO
from pathlib import Path

import pytest
from docutils.core import publish_doctree

from myst_parser.parsers.docutils_ import Parser

FIXTURE_PATH = Path(__file__).parent.joinpath("fixtures")


@pytest.mark.param_file(FIXTURE_PATH / "mock_include.md")
def test_render(file_params, tmp_path, monkeypatch, normalize_doctree_xml):
    monkeypatch.chdir(tmp_path)

    tmp_path.joinpath("other.md").write_text("a\nb\nc")
    tmp_path.joinpath("fmatter.md").write_text("---\na: 1\n---\nb")

    doctree = publish_doctree(
        file_params.content,
        parser=Parser(),
        settings_overrides={"myst_highlight_code_blocks": False},
    )

    doctree["source"] = "tmpdir/test.md"
    output = (
        normalize_doctree_xml(doctree.pformat())
        .replace(str(tmp_path) + os.sep, "tmpdir/")
        .rstrip()
    )

    file_params.assert_expected(output, rstrip=True)


@pytest.mark.param_file(FIXTURE_PATH / "mock_include_errors.md")
def test_errors(file_params, tmp_path, monkeypatch):
    if file_params.title.startswith("Non-existent path") and os.name == "nt":
        pytest.skip("tmp_path not converted correctly on Windows")

    monkeypatch.chdir(tmp_path)

    tmp_path.joinpath("bad.md").write_text("{a}`b`")
    # The role sits on line 3, so a warning reported against any other line is
    # the include's own line attribution being off.
    tmp_path.joinpath("bad_line3.md").write_text("line one\n\n{a}`b`\n")
    tmp_path.joinpath("bad_skipped.md").write_text("skipped\nskipped2\n\n{a}`b`\n")
    tmp_path.joinpath("bad_frontmatter.md").write_text("---\nx: 1\n---\n\n{a}`b`\n")
    tmp_path.joinpath("bad_inner.md").write_text("inner one\n\n{a}`b`\n")
    tmp_path.joinpath("bad_outer.md").write_text(
        "outer line\n\n```{include} bad_inner.md\n```\n"
    )
    tmp_path.joinpath("bad_after.md").write_text(
        "line one\nline two\nSTART-HERE\nline four\n{a}`b`"
    )
    tmp_path.joinpath("bad_marker2.md").write_text(
        "x\n<!-- a -->\n<!-- b -->\n\n{a}`b`\n"
    )
    tmp_path.joinpath("bad_negative.md").write_text("a\nb\nc\n\n{a}`b`\n")
    # bytes, so the CRLF line endings are kept on every platform
    tmp_path.joinpath("bad_crlf.md").write_bytes(b"a\r\nMARK\r\n\r\n{a}`b`\r\n")
    tmp_path.joinpath("bad_between.md").write_text(
        "a\nSTART\nmid\n\n{a}`b`\nEND\n{c}`d`\n"
    )
    tmp_path.joinpath("bad_inner2.md").write_text("skip\ninner\n\n{c}`d`\n")
    tmp_path.joinpath("bad_outer2.md").write_text(
        "outer\n\n```{include} bad_inner2.md\n:start-line: 1\n```\n\n{a}`b`\n"
    )

    report_stream = StringIO()
    publish_doctree(
        file_params.content,
        source_path=str(tmp_path / "test.md"),
        parser=Parser(),
        settings_overrides={"halt_level": 6, "warning_stream": report_stream},
    )

    file_params.assert_expected(
        report_stream.getvalue().replace(str(tmp_path) + os.sep, "tmpdir/"),
        rstrip=True,
    )


def test_number_lines_import(tmp_path, monkeypatch):
    """A literal include with ``:number-lines:`` works when docutils'
    ``directives.body`` no longer re-exports ``NumberLines`` (docutils 1.0).
    """
    from docutils import nodes
    from docutils.parsers.rst.directives import body

    monkeypatch.delattr(body, "NumberLines", raising=False)
    monkeypatch.chdir(tmp_path)
    tmp_path.joinpath("other.txt").write_text("a\nb\n")

    doctree = publish_doctree(
        "```{include} other.txt\n:literal:\n:number-lines: 3\n```\n",
        parser=Parser(),
    )

    (literal,) = doctree.findall(nodes.literal_block)
    numbers = [node.astext() for node in literal.findall(nodes.inline)]
    assert numbers == ["3 ", "4 "]
    assert literal.astext() == "3 a\n4 b"


def test_nested_include_preserves_relative_images(tmp_path, monkeypatch):
    from docutils import nodes

    monkeypatch.chdir(tmp_path)
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "inner.md").write_text("Nested text")
    (sub / "outer.md").write_text(
        "![before](before.png)\n\n```{include} inner.md\n```\n\n![after](after.png)\n"
    )

    doctree = publish_doctree(
        "```{include} sub/outer.md\n:relative-images:\n```\n\n![root](root.png)\n",
        parser=Parser(),
        source_path=str(tmp_path / "index.md"),
    )

    assert [image["uri"] for image in doctree.findall(nodes.image)] == [
        "sub/before.png",
        "sub/after.png",
        "root.png",
    ]
