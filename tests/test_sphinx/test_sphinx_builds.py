"""Uses sphinx's pytest fixture to run builds.

see conftest.py for fixture usage
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import pytest
from sphinx.util.console import strip_colors

SOURCE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "sourcedirs"))


@pytest.mark.sphinx(
    buildername="html",
    srcdir=os.path.join(SOURCE_DIR, "basic"),
    freshenv=True,
    confoverrides={"myst_enable_extensions": ["dollarmath"]},
)
def test_basic(
    app,
    status,
    warning,
    get_sphinx_app_doctree,
    get_sphinx_app_output,
):
    """basic test."""
    app.build()

    assert "build succeeded" in status.getvalue()  # Build succeeded
    warnings = warning.getvalue().strip()
    assert warnings == ""

    try:
        get_sphinx_app_doctree(
            app,
            docname="content",
            regress=True,
            replace={},
        )
    finally:
        get_sphinx_app_doctree(
            app,
            docname="content",
            resolve=True,
            regress=True,
            replace={},
        )
    get_sphinx_app_output(
        app,
        filename="content.html",
        regress_html=True,
        regress_ext=".html",
    )

    assert app.env.metadata["content"] == {
        "author": "Chris Sewell",
        "authors": ["Chris Sewell", "Chris Hodgraf"],
        "organization": "EPFL",
        "address": "1 Cedar Park Close\nThundersley\nEssex\n",
        "contact": "https://example.com",
        "version": "1.0",
        "revision": "1.1",
        "status": "good",
        "date": "2/12/1985",
        "copyright": "MIT",
        "other": "Something else",
        "other_dict": '{"key": "value"}',
        "wordcount": {"minutes": 0, "words": 57},
    }


@pytest.mark.sphinx(
    buildername="html",
    srcdir=os.path.join(SOURCE_DIR, "references"),
    freshenv=True,
    confoverrides={
        "myst_enable_extensions": ["dollarmath"],
        "show_warning_types": True,
    },
)
def test_references(
    app,
    status,
    warning,
    get_sphinx_app_doctree,
    get_sphinx_app_output,
):
    """Test reference resolution."""
    app.build()

    assert "build succeeded" in status.getvalue()  # Build succeeded
    # should be one warning:
    # WARNING: Multiple matches found for 'duplicate':
    # inter:py:module:duplicate, inter:std:label:duplicate [myst.iref_ambiguous]
    warnings = warning.getvalue().strip().splitlines()
    assert len(warnings) == 1
    assert "[myst.iref_ambiguous]" in warnings[0]

    try:
        get_sphinx_app_doctree(app, docname="index", regress=True)
    finally:
        try:
            get_sphinx_app_doctree(app, docname="index", resolve=True, regress=True)
        finally:
            get_sphinx_app_output(
                app,
                filename="index.html",
                regress_html=True,
                replace={"Permalink to this headline": "Permalink to this heading"},
            )


@pytest.mark.sphinx(
    buildername="singlehtml",
    srcdir=os.path.join(SOURCE_DIR, "references_singlehtml"),
    freshenv=True,
    confoverrides={"nitpicky": True},
)
def test_references_singlehtml(
    app,
    status,
    warning,
    get_sphinx_app_doctree,
    get_sphinx_app_output,
):
    """Test reference resolution for singlehtml builds."""
    app.build()

    assert "build succeeded" in status.getvalue()  # Build succeeded
    warnings = warning.getvalue().strip()
    assert warnings == ""

    # try:
    #     get_sphinx_app_doctree(app, docname="index", regress=True)
    # finally:
    #     get_sphinx_app_doctree(app, docname="index", resolve=True, regress=True)

    try:
        get_sphinx_app_doctree(
            app,
            docname="other/other",
            regress=True,
            replace={"other\\other.md": "other/other.md"},
        )
    finally:
        get_sphinx_app_doctree(
            app,
            docname="other/other",
            resolve=True,
            regress=True,
            replace={
                "other\\other.md": "other/other.md",
            },
        )

    get_sphinx_app_output(
        app,
        filename="index.html",
        buildername="singlehtml",
        regress_html=True,
        replace={
            "Permalink to this headline": "Permalink to this heading",
            # changed in sphinx 7.3
            '="#document-index': '="index.html#document-index',
            '="#document-other': '="index.html#document-other',
            # change in sphinx 8
            'href="index.html#': 'href="#',
        },
    )


@pytest.mark.sphinx(
    buildername="html",
    srcdir=os.path.join(SOURCE_DIR, "heading_slug_func"),
    freshenv=True,
)
def test_heading_slug_func(
    app,
    status,
    warning,
    get_sphinx_app_doctree,
    get_sphinx_app_output,
):
    """Test heading_slug_func configuration."""
    app.build()

    assert "build succeeded" in status.getvalue()  # Build succeeded
    warnings = warning.getvalue().strip()
    assert warnings == ""

    try:
        get_sphinx_app_doctree(app, docname="index", regress=True)
    finally:
        get_sphinx_app_doctree(app, docname="index", resolve=True, regress=True)
    get_sphinx_app_output(
        app,
        filename="index.html",
        regress_html=True,
        replace={"Permalink to this headline": "Permalink to this heading"},
    )


@pytest.mark.sphinx(
    buildername="html",
    srcdir=os.path.join(SOURCE_DIR, "extended_syntaxes"),
    freshenv=True,
)
def test_extended_syntaxes(
    app,
    status,
    warning,
    get_sphinx_app_doctree,
    get_sphinx_app_output,
    monkeypatch,
):
    """test setting addition configuration values."""
    from myst_parser.mdit_to_docutils.sphinx_ import SphinxRenderer

    monkeypatch.setattr(SphinxRenderer, "_random_label", lambda self: "mock-uuid")
    app.build()
    assert "build succeeded" in status.getvalue()  # Build succeeded
    warnings = warning.getvalue().strip()
    assert warnings == ""

    try:
        get_sphinx_app_doctree(
            app,
            docname="index",
            regress=True,
        )
    finally:
        get_sphinx_app_output(
            app,
            filename="index.html",
            regress_html=True,
            replace={"Permalink to this headline": "Permalink to this heading"},
        )


@pytest.mark.sphinx(
    buildername="text",
    srcdir=os.path.join(SOURCE_DIR, "extended_syntaxes"),
    freshenv=True,
)
def test_extended_syntaxes_text(
    app,
    status,
    warning,
    get_sphinx_app_output,
    monkeypatch,
    file_regression,
):
    """test setting addition configuration values."""
    from myst_parser.mdit_to_docutils.sphinx_ import SphinxRenderer

    monkeypatch.setattr(SphinxRenderer, "_random_label", lambda self: "mock-uuid")
    app.build()
    assert "build succeeded" in status.getvalue()  # Build succeeded
    warnings = warning.getvalue().strip()
    assert warnings == ""
    content = get_sphinx_app_output(
        app,
        buildername="text",
        filename="index.txt",
    )
    file_regression.check(content, encoding="utf8")


@pytest.mark.skipif(
    sys.platform == "win32",
    reason="original_uri attribute handling differs on Windows",
)
@pytest.mark.sphinx(
    buildername="html", srcdir=os.path.join(SOURCE_DIR, "includes"), freshenv=True
)
def test_includes(
    app,
    status,
    warning,
    get_sphinx_app_doctree,
    get_sphinx_app_output,
):
    """Test of include directive."""
    app.build()

    assert "build succeeded" in status.getvalue()  # Build succeeded
    warnings = warning.getvalue().strip()
    assert warnings == ""

    try:
        get_sphinx_app_doctree(
            app,
            docname="index",
            regress=True,
            rstrip_lines=True,
            # fix for Windows CI
            replace={
                r"subfolder\example2.jpg": "subfolder/example2.jpg",
                r"subfolder\\example2.jpg": "subfolder/example2.jpg",
                r"subfolder\\\\example2.jpg": "subfolder/example2.jpg",
                # added in sphinx 7.2 (#9846)
                'original_uri="/subfolder/example2.jpg" ': "",
            },
        )
    finally:
        get_sphinx_app_output(
            app,
            filename="index.html",
            regress_html=True,
            replace={
                "Permalink to this headline": "Permalink to this heading",
                r"'subfolder\\example2'": "'subfolder/example2'",
                r'uri="subfolder\\example2"': 'uri="subfolder/example2"',
                "_images/example21.jpg": "_images/example2.jpg",
            },
        )


@pytest.mark.sphinx(
    buildername="html",
    srcdir=os.path.join(SOURCE_DIR, "include_from_rst"),
    freshenv=True,
)
def test_include_from_rst(
    app,
    status,
    warning,
    get_sphinx_app_doctree,
):
    """Test of include directive inside RST file."""
    app.build()

    assert "build succeeded" in status.getvalue()  # Build succeeded
    warnings = warning.getvalue().strip()
    assert warnings == ""

    get_sphinx_app_doctree(
        app,
        docname="index",
        regress=True,
        regress_ext=".xml",
    )


@pytest.mark.sphinx(
    buildername="html", srcdir=os.path.join(SOURCE_DIR, "footnotes"), freshenv=True
)
def test_footnotes(
    app,
    status,
    warning,
    get_sphinx_app_doctree,
    get_sphinx_app_output,
):
    """Test of include directive."""
    app.build()

    assert "build succeeded" in status.getvalue()  # Build succeeded
    warnings = strip_colors(warning.getvalue()).replace(
        str(app.srcdir) + os.path.sep, "source/"
    )
    # print(warnings)
    assert (
        warnings.strip()
        == """
source/footnote_md.md:29: WARNING: Footnote [1] is not referenced. [ref.footnote]
source/footnote_md.md:31: WARNING: Footnote [#] is not referenced. [ref.footnote]
source/footnote_rst.rst:26: WARNING: Footnote [1] is not referenced. [ref.footnote]
source/footnote_rst.rst:28: WARNING: Footnote [#] is not referenced. [ref.footnote]
""".strip()
    )

    try:
        get_sphinx_app_doctree(app, docname="footnote_md", regress=True)
    finally:
        get_sphinx_app_output(
            app,
            filename="footnote_md.html",
            regress_html=True,
            regress_ext=".html",
            replace={
                'role="note">': 'role="doc-footnote">',  # changed in docutils 0.20
            },
        )


@pytest.mark.sphinx(
    buildername="html",
    srcdir=os.path.join(SOURCE_DIR, "commonmark_only"),
    freshenv=True,
)
def test_commonmark_only(
    app,
    status,
    warning,
    get_sphinx_app_doctree,
    get_sphinx_app_output,
):
    """test setting addition configuration values."""
    app.build()
    assert "build succeeded" in status.getvalue()  # Build succeeded
    warnings = warning.getvalue().strip()
    assert "lexer name '{note}'" in warnings

    try:
        get_sphinx_app_doctree(app, docname="index", regress=True)
    finally:
        get_sphinx_app_output(
            app,
            filename="index.html",
            regress_html=True,
            replace={"Permalink to this headline": "Permalink to this heading"},
        )


@pytest.mark.sphinx(
    buildername="html",
    srcdir=os.path.join(SOURCE_DIR, "substitutions"),
    freshenv=True,
)
def test_substitutions(
    app,
    status,
    warning,
    get_sphinx_app_doctree,
    get_sphinx_app_output,
    file_regression,
    normalize_doctree_xml,
):
    """test setting addition configuration values."""
    app.build()
    assert "build succeeded" in status.getvalue()  # Build succeeded
    warnings = warning.getvalue().strip()
    assert warnings == ""

    try:
        get_sphinx_app_doctree(app, docname="index", regress=True)
        file_regression.check(
            normalize_doctree_xml(
                get_sphinx_app_doctree(app, docname="other").pformat()
            ),
            extension=".other.xml",
        )
    finally:
        get_sphinx_app_output(app, filename="index.html", regress_html=True)


@pytest.mark.sphinx(
    buildername="html",
    srcdir=os.path.join(SOURCE_DIR, "frontmatter_metadata"),
    freshenv=True,
)
def test_frontmatter_metadata(
    app,
    status,
    warning,
    get_sphinx_app_doctree,
    file_regression,
    normalize_doctree_xml,
):
    """Test that a document can access its own front matter via ``env.metadata``."""
    app.build()
    assert "build succeeded" in status.getvalue()
    assert warning.getvalue().strip() == ""

    # values should be the same strings that sphinx's MetadataCollector stores,
    # except for ``tocdepth``, which it converts to an integer
    ignore = {"myst_slugs", "wordcount"}  # added separately by the renderer
    metadata = {k: v for k, v in app.env.metadata["index"].items() if k not in ignore}
    assert metadata == {
        "tocdepth": 2,
        "last_review_date": "1970-09-08",
        "reviewers": '["alice", "bob"]',
        "links": '{"home": "https://example.com"}',
    }

    # front matter of a Markdown file parsed into another document
    # (here an rST ``include`` with ``:parser:``) must not be added to the
    # including document's metadata: the collector never sees that front matter,
    # so nothing would ever overwrite or remove it
    assert "leaked" not in app.env.metadata["host"]

    get_sphinx_app_doctree(app, docname="index", regress=True)
    file_regression.check(
        normalize_doctree_xml(get_sphinx_app_doctree(app, docname="other").pformat()),
        extension=".other.xml",
    )


@pytest.mark.sphinx(
    buildername="html",
    srcdir=os.path.join(SOURCE_DIR, "substitutions_missing"),
    freshenv=True,
)
def test_substitutions_missing(
    app,
    status,
    warning,
):
    """Test that missing substitution generate warning without '.rst' suffix in location."""
    app.build()
    assert "build succeeded" in status.getvalue()  # Build succeeded
    warnings = warning.getvalue().strip().splitlines()
    assert len(warnings) == 1
    assert (
        "index.md:5: WARNING: Substitution error:UndefinedError: 'missing' is undefined [myst.substitution]"
        in warnings[0]
    )


@pytest.mark.sphinx(
    buildername="html",
    srcdir=os.path.join(SOURCE_DIR, "substitutions_dashed_key"),
    freshenv=True,
)
def test_substitutions_dashed_key(
    app,
    status,
    warning,
    get_sphinx_app_output,
):
    """
    Regression test for
    https://github.com/executablebooks/MyST-Parser/issues/1007

    A substitution key containing a dash (e.g. ``foo-bar``) must be
    looked up as a single key, not parsed by Jinja2 as a subtraction
    expression (``foo - bar``, two separate, likely-undefined names).
    Plain keys and circular-reference detection must continue to work
    as before.
    """
    app.build()
    assert "build succeeded" in status.getvalue()

    warnings = warning.getvalue().strip().splitlines()
    assert len(warnings) == 1
    assert "circular substitution reference: {'circ-a'}" in warnings[0]

    output = get_sphinx_app_output(app, filename="index.html")
    assert "Foobar" in output
    assert "PlainValue" in output
    # The circular substitution should not have rendered a value.
    assert "{{circ-a}}" not in output
    assert "{{circ-b}}" not in output


@pytest.mark.sphinx(
    buildername="html",
    srcdir=os.path.join(SOURCE_DIR, "attrs_block_duplicate_ids"),
    freshenv=True,
)
def test_attrs_block_duplicate_ids(
    app,
    status,
    warning,
):
    """Test that a duplicated ``{#id}`` warns, rather than aborting the build."""
    app.build()
    assert "build succeeded" in status.getvalue()  # Build succeeded
    warnings = strip_colors(warning.getvalue()).strip().splitlines()
    assert len(warnings) == 3
    assert warnings[0].endswith(
        'index.md:7: WARNING: Duplicate explicit target name: "sec". [docutils]'
    )
    # the paragraph warning has no line number yet: allow one to be added later
    assert re.search(
        r'index\.md:\d*: WARNING: Duplicate explicit target name: "para"\. \[docutils\]$',
        warnings[1],
    )
    assert warnings[2].endswith(
        'index.md:20: WARNING: Duplicate explicit target name: "rub". [docutils]'
    )
    assert Path(app.outdir, "index.html").exists()


@pytest.mark.sphinx(
    buildername="gettext", srcdir=os.path.join(SOURCE_DIR, "gettext"), freshenv=True
)
def test_gettext(
    app,
    status,
    warning,
    get_sphinx_app_output,
    file_regression,
):
    """Test gettext message extraction."""
    app.build()
    assert "build succeeded" in status.getvalue()  # Build succeeded
    warnings = warning.getvalue().strip()
    assert warnings == ""

    output = get_sphinx_app_output(app, filename="index.pot", buildername="gettext")
    output = re.sub(r"POT-Creation-Date: [0-9: +-]+", "POT-Creation-Date: ", output)
    output = re.sub(r"Copyright \(C\) [0-9]{4}", "Copyright (C) XXXX", output)

    file_regression.check(output, extension=".pot")


@pytest.mark.skipif(
    sys.platform == "win32",
    reason="Unicode encoding issues on Windows",
)
@pytest.mark.sphinx(
    buildername="html",
    srcdir=os.path.join(SOURCE_DIR, "gettext"),
    freshenv=True,
    confoverrides={"language": "fr", "gettext_compact": False, "locale_dirs": ["."]},
)
def test_gettext_html(
    app,
    status,
    warning,
    get_sphinx_app_doctree,
    get_sphinx_app_output,
):
    """Test gettext message extraction."""
    app.build()
    assert "build succeeded" in status.getvalue()  # Build succeeded
    warnings = warning.getvalue().strip()
    assert warnings == ""

    try:
        get_sphinx_app_doctree(
            app,
            docname="index",
            regress=True,
        )
    finally:
        get_sphinx_app_doctree(
            app,
            docname="index",
            resolve=True,
            regress=True,
        )
    get_sphinx_app_output(
        app,
        filename="index.html",
        regress_html=True,
        regress_ext=".html",
        replace={},
    )


@pytest.mark.sphinx(
    buildername="gettext",
    srcdir=os.path.join(SOURCE_DIR, "gettext"),
    freshenv=True,
    confoverrides={
        "gettext_additional_targets": [
            "index",
            "literal-block",
            "doctest-block",
            "raw",
            "image",
        ],
    },
)
def test_gettext_additional_targets(
    app,
    status,
    warning,
    get_sphinx_app_output,
    file_regression,
):
    """Test gettext message extraction."""
    app.build()
    assert "build succeeded" in status.getvalue()  # Build succeeded
    warnings = warning.getvalue().strip()
    assert warnings == ""

    output = get_sphinx_app_output(app, filename="index.pot", buildername="gettext")
    output = re.sub(r"POT-Creation-Date: [0-9: +-]+", "POT-Creation-Date: ", output)
    output = re.sub(r"Copyright \(C\) [0-9]{4}", "Copyright (C) XXXX", output)

    file_regression.check(output, extension=".pot")


@pytest.mark.sphinx(
    buildername="html",
    srcdir=os.path.join(SOURCE_DIR, "mathjax"),
    freshenv=True,
    confoverrides={"myst_enable_extensions": ["dollarmath"]},
)
def test_mathjax_warning(
    app,
    status,
    warning,
):
    """Test mathjax config override warning."""
    app.build()
    assert "build succeeded" in status.getvalue()  # Build succeeded
    warnings = warning.getvalue().strip()
    assert (
        "overridden by myst-parser: 'other' -> 'tex2jax_process|mathjax_process|math|output_area'"
        in warnings
    )


@pytest.mark.sphinx(
    buildername="html",
    srcdir=os.path.join(SOURCE_DIR, "mathjax_default"),
    freshenv=True,
    confoverrides={"myst_enable_extensions": ["dollarmath"]},
)
def test_mathjax_default(
    app,
    status,
    warning,
):
    """Test mathjax processHtmlClass is set even without user config."""
    app.build()
    assert "build succeeded" in status.getvalue()
    warnings = warning.getvalue().strip()
    assert "overridden by myst-parser" not in warnings
    # Verify processHtmlClass was applied to the appropriate config
    if hasattr(app.config, "mathjax4_config"):
        config = app.config.mathjax4_config
    else:
        config = app.config.mathjax3_config
    assert config["options"]["processHtmlClass"] == (
        "tex2jax_process|mathjax_process|math|output_area"
    )


@pytest.mark.sphinx(
    buildername="html",
    srcdir=os.path.join(SOURCE_DIR, "mathjax_default"),
    freshenv=True,
    confoverrides={
        "myst_enable_extensions": ["dollarmath"],
        "myst_update_mathjax": False,
    },
)
def test_mathjax_no_override(
    app,
    status,
    warning,
):
    """Test that myst_update_mathjax=False prevents config override."""
    app.build()
    assert "build succeeded" in status.getvalue()
    # processHtmlClass should NOT have been set
    if hasattr(app.config, "mathjax4_config"):
        assert app.config.mathjax4_config is None
    else:
        assert app.config.mathjax3_config is None


@pytest.mark.skipif(
    int(__import__("sphinx").__version__.split(".")[0]) < 9,
    reason="mathjax4_config not available before Sphinx 9",
)
@pytest.mark.sphinx(
    buildername="html",
    srcdir=os.path.join(SOURCE_DIR, "mathjax4"),
    freshenv=True,
    confoverrides={"myst_enable_extensions": ["dollarmath"]},
)
def test_mathjax4_warning(
    app,
    status,
    warning,
):
    """Test mathjax4_config override warning (Sphinx 9+)."""
    app.build()
    assert "build succeeded" in status.getvalue()
    warnings = warning.getvalue().strip()
    assert (
        "overridden by myst-parser: 'other' -> 'tex2jax_process|mathjax_process|math|output_area'"
        in warnings
    )


@pytest.mark.skipif(
    int(__import__("sphinx").__version__.split(".")[0]) < 9,
    reason="mathjax4_config not available before Sphinx 9",
)
@pytest.mark.sphinx(
    buildername="html",
    srcdir=os.path.join(SOURCE_DIR, "mathjax"),
    freshenv=True,
    confoverrides={"myst_enable_extensions": ["dollarmath"]},
)
def test_mathjax3_config_on_sphinx9(
    app,
    status,
    warning,
):
    """Test that explicit mathjax3_config is still respected on Sphinx 9."""
    app.build()
    assert "build succeeded" in status.getvalue()
    warnings = warning.getvalue().strip()
    # mathjax3_config was explicitly set, so myst should modify it (not mathjax4_config)
    assert "mathjax3_config" in warnings
    assert app.config.mathjax3_config["options"]["processHtmlClass"] == (
        "tex2jax_process|mathjax_process|math|output_area"
    )


@pytest.mark.skipif(
    sys.platform == "win32",
    reason="Unicode encoding issues on Windows",
)
@pytest.mark.sphinx(
    buildername="html",
    srcdir=os.path.join(SOURCE_DIR, "fieldlist"),
    freshenv=True,
)
def test_fieldlist_extension(
    app,
    status,
    warning,
    get_sphinx_app_doctree,
    get_sphinx_app_output,
):
    """test setting addition configuration values."""
    app.build()
    assert "build succeeded" in status.getvalue()  # Build succeeded
    warnings = warning.getvalue().strip()
    assert warnings == ""

    try:
        get_sphinx_app_doctree(
            app,
            docname="index",
            regress=True,
            replace={},
        )
    finally:
        get_sphinx_app_output(
            app,
            filename="index.html",
            regress_html=True,
            regress_ext=".html",
        )


@pytest.mark.sphinx(
    buildername="texinfo",
    srcdir=os.path.join(SOURCE_DIR, "texinfo"),
    freshenv=True,
)
def test_texinfo(app, status, warning):
    """Test Texinfo builds."""
    app.build()
    assert "build succeeded" in status.getvalue()  # Build succeeded
    warnings = warning.getvalue().strip()
    assert warnings == ""


@pytest.mark.sphinx(
    buildername="html",
    srcdir=os.path.join(SOURCE_DIR, "includes"),
    freshenv=True,
)
def test_include_read_event(app, status, warning):
    """Test that include-read event is emitted correctly."""

    include_read_events = []

    def handle_include_read(
        app, relative_path: Path, parent_docname: str, content: list[str]
    ) -> None:
        include_read_events.append((relative_path, parent_docname, content))

    app.connect("include-read", handle_include_read)
    app.build()
    assert "build succeeded" in status.getvalue()  # Build succeeded
    warnings = warning.getvalue().strip()
    assert warnings == ""
    expected = [
        ("../include_from_rst/include.md", "index"),
        ("include1.inc.md", "index"),
        (os.path.join("subfolder", "include2.inc.md"), "include1.inc"),
        ("include_code.py", "index"),
        ("include_code.py", "index"),
        ("include_literal.txt", "index"),
        ("include_literal.txt", "index"),
    ]
    expected_events = []
    for include_file_name, parent_docname in expected:
        with open(os.path.join(SOURCE_DIR, "includes", include_file_name)) as file:
            content = file.read()
        expected_events.append((Path(include_file_name), parent_docname, [content]))
    assert len(include_read_events) == len(expected_events), "Wrong number of events"
    for evt in expected_events:
        assert evt in include_read_events


@pytest.mark.parametrize(
    "extensions",
    [
        pytest.param(
            ["myst_parser", "myst_setup_again"],
            marks=pytest.mark.sphinx(
                buildername="html",
                srcdir=os.path.join(SOURCE_DIR, "setup_twice"),
                freshenv=True,
                confoverrides={"extensions": ["myst_parser", "myst_setup_again"]},
            ),
            id="myst_parser-first",
        ),
        pytest.param(
            ["myst_setup_again", "myst_parser"],
            marks=pytest.mark.sphinx(
                buildername="html",
                srcdir=os.path.join(SOURCE_DIR, "setup_twice"),
                freshenv=True,
                confoverrides={"extensions": ["myst_setup_again", "myst_parser"]},
            ),
            id="myst_parser-second",
        ),
    ],
)
def test_setup_sphinx_twice(app, status, warning, extensions):
    """Running ``setup_sphinx`` twice on one app is a no-op the second time.

    myst-nb calls ``setup_sphinx`` from its own setup, so listing both
    ``myst_parser`` and ``myst_nb`` in ``extensions`` used to crash with
    ``ValueError: list.remove(x): x not in list`` (#962, #1052).
    """
    from sphinx.transforms import (
        UnreferencedFootnotesDetector as SphinxUnreferencedFootnotesDetector,
    )

    from myst_parser.mdit_to_docutils.transforms import UnreferencedFootnotesDetector
    from myst_parser.sphinx_ext.myst_refs import MystReferenceResolver

    assert app.config.extensions == extensions
    # the transforms are registered exactly once
    assert SphinxUnreferencedFootnotesDetector not in app.registry.transforms
    assert app.registry.transforms.count(UnreferencedFootnotesDetector) == 1
    assert app.registry.post_transforms.count(MystReferenceResolver) == 1
    # the parser is registered, whichever call asked for it
    assert app.registry.source_suffix[".md"] == "markdown"

    app.build()

    assert "build succeeded" in status.getvalue()  # Build succeeded
    warnings = warning.getvalue().strip()
    assert warnings == ""
    assert "index" in app.env.found_docs


def test_eval_rst_automodule_docstring_headings_no_duplicate_label(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Implicit headings inside ``{eval-rst}`` (e.g. ``automodule`` docstrings) are not
    promoted to explicit global labels, while explicit ``.. _label:`` targets still resolve (#829).
    """
    import io

    from sphinx.application import Sphinx

    pkg = tmp_path / "myproj"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("", encoding="utf8")
    for mod in ("foo", "bar"):
        (pkg / f"{mod}.py").write_text(
            f'"""The {mod} module.\n\nIntroduction\n============\n\n'
            'Details.\n\nMore\n----\n\nSubdetails.\n"""\n',
            encoding="utf8",
        )
    monkeypatch.syspath_prepend(str(tmp_path))

    srcdir = tmp_path / "docs"
    srcdir.mkdir()
    (srcdir / "conf.py").write_text(
        'extensions = ["myst_parser", "sphinx.ext.autodoc"]\n',
        encoding="utf8",
    )
    (srcdir / "index.md").write_text(
        "# Index\n\n```{toctree}\nfoo\nbar\n```\n\n"
        "See {ref}`Foo module <foo-explicit>` and {ref}`foo-nested`.\n",
        encoding="utf8",
    )
    (srcdir / "foo.md").write_text(
        "# myproj.foo\n\n```{eval-rst}\n.. _foo-explicit:\n\n"
        ".. automodule:: myproj.foo\n\n"
        "   .. _foo-nested:\n\n"
        "   Notes\n   -----\n\n   Extra.\n```\n",
        encoding="utf8",
    )
    (srcdir / "bar.md").write_text(
        "# myproj.bar\n\n```{eval-rst}\n.. automodule:: myproj.bar\n```\n",
        encoding="utf8",
    )

    status = io.StringIO()
    warning = io.StringIO()
    app = Sphinx(
        srcdir=str(srcdir),
        confdir=str(srcdir),
        outdir=str(tmp_path / "out"),
        doctreedir=str(tmp_path / "doctrees"),
        buildername="html",
        status=status,
        warning=warning,
        freshenv=True,
    )
    app.build()

    assert "build succeeded" in status.getvalue()
    assert warning.getvalue().strip() == ""
    std_labels = app.env.domaindata["std"]["labels"]
    assert "introduction" not in std_labels
    assert "more" not in std_labels
    assert "foo-nested" in std_labels
    index_html = (tmp_path / "out" / "index.html").read_text(encoding="utf8")
    assert 'href="foo.html#foo-nested"' in index_html
