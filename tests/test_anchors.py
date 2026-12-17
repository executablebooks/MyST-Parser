import re
from io import StringIO
from unittest import mock

from docutils import nodes
from docutils.core import publish_doctree

from myst_parser.cli import print_anchors
from myst_parser.parsers.docutils_ import Parser


def _run_cli(text: str, *args: str) -> str:
    """Run the ``myst-anchors`` CLI on ``text`` and return its output."""
    out_stream = StringIO()
    with mock.patch("sys.stdin", StringIO(text)), mock.patch("sys.stdout", out_stream):
        print_anchors(list(args))
    out_stream.seek(0)
    return out_stream.read()


def test_print_anchors():
    assert _run_cli("# a\n\n## b\n\ntext", "-l", "1").strip() == '<h1 id="a"></h1>'


def test_print_anchors_duplicates():
    """Duplicate headings are suffixed as x, x-1, x-2."""
    out = _run_cli("# a\n\n# a\n\n# a", "-l", "1")
    assert re.findall(r'id="([^"]*)"', out) == ["a", "a-1", "a-2"]


def test_print_anchors_gitlab():
    """``--slug-func gitlab`` applies the gitlab preset (digits-only -> anchor-)."""
    out = _run_cli("# 2.0", "-l", "1", "--slug-func", "gitlab")
    assert re.findall(r'id="([^"]*)"', out) == ["anchor-20"]


def test_print_anchors_docutils():
    """``--slug-func docutils`` applies the make_id-style preset (with dedup)."""
    out = _run_cli(
        "# Hello World\n\n# Straße & Œuvre\n\n# Hello World",
        "-l",
        "1",
        "--slug-func",
        "docutils",
    )
    assert re.findall(r'id="([^"]*)"', out) == [
        "hello-world",
        "strasze-oeuvre",
        "hello-world-1",
    ]


# a corpus exercising duplicates, dotted/digit titles, non-latin scripts,
# inline code, emphasis and internal whitespace
CROSS_CHECK_CORPUS = """\
# Dup

# Dup

# Dup

# Ubuntu 20.04

# lxc.env for environment variables

# 3rd party

# 2.0

# Привет Мир

# 中文标题

# Some `code` here

# Some *emphasis* text

# x  y
"""


def test_anchor_slugs_match_renderer():
    """Single source of truth: the CLI and the docutils renderer agree.

    The ids emitted by the ``myst-anchors`` CLI (in document order) must equal
    the ``slug`` attributes stamped on section nodes by the docutils parser.
    """
    cli_out = _run_cli(CROSS_CHECK_CORPUS, "-l", "6")
    cli_ids = re.findall(r'id="([^"]*)"', cli_out)

    doctree = publish_doctree(
        CROSS_CHECK_CORPUS,
        parser=Parser(),
        settings_overrides={"myst_heading_anchors": 6, "doctitle_xform": False},
    )
    doc_slugs = [
        section["slug"]
        for section in doctree.findall(nodes.section)
        if "slug" in section
    ]

    assert cli_ids == doc_slugs


# docutils cross-check corpus: duplicates, dotted/digit titles, digraphs,
# inline code and internal whitespace, all with *non-empty* docutils slugs.
# Empty-slug titles (e.g. `# 2.0`, `# 中文标题`) are deliberately excluded:
# the renderer drops them from deduplication (empty slug -> no anchor), a
# renderer-only rule that the CLI's anchors plugin does not implement.
DOCUTILS_CROSS_CHECK_CORPUS = """\
# Dup

# Dup

# Ubuntu 20.04

# lxc.env for environment variables

# 3rd party

# Straße & Œuvre

# Some `code` here

# Some *emphasis* text

# x  y
"""


def test_anchor_slugs_match_renderer_docutils():
    """The CLI and the docutils renderer agree under the ``docutils`` preset."""
    cli_out = _run_cli(
        DOCUTILS_CROSS_CHECK_CORPUS, "-l", "6", "--slug-func", "docutils"
    )
    cli_ids = re.findall(r'id="([^"]*)"', cli_out)

    doctree = publish_doctree(
        DOCUTILS_CROSS_CHECK_CORPUS,
        parser=Parser(),
        settings_overrides={
            "myst_heading_anchors": 6,
            "doctitle_xform": False,
            "myst_heading_slug_func": "docutils",
        },
    )
    doc_slugs = [
        section["slug"]
        for section in doctree.findall(nodes.section)
        if "slug" in section
    ]

    assert cli_ids == doc_slugs


def test_duplicate_heading_slugs_linear():
    """The renderer deduplicates heading slugs in a linear number of probes.

    ``n`` headings with the same title used to take about ``n^2 / 2``
    membership probes (quadratic time in the size of the document),
    because each duplicate restarted its search at ``a-1``.
    """
    import myst_parser.mdit_to_docutils.base as base_module
    from myst_parser.slugs import unique_slug

    class CountingSlugs:
        """Wraps the renderer's slug mapping, counting membership probes."""

        probes = 0

        def __init__(self, slugs):
            self.slugs = slugs

        def __contains__(self, item):
            CountingSlugs.probes += 1
            return item in self.slugs

    def counting_unique_slug(slug, existing, **kwargs):
        return unique_slug(slug, CountingSlugs(existing), **kwargs)

    n = 500
    with mock.patch.object(base_module, "unique_slug", counting_unique_slug):
        doctree = publish_doctree(
            "# a\n\n" * n,
            parser=Parser(),
            settings_overrides={"myst_heading_anchors": 1, "doctitle_xform": False},
        )
    slugs = [s["slug"] for s in doctree.findall(nodes.section)]
    assert slugs == ["a"] + [f"a-{i}" for i in range(1, n)]
    assert CountingSlugs.probes <= 2 * n


def test_duplicate_heading_slugs_reset_per_document():
    """The memory of the next slug suffix starts afresh for each document."""
    for _ in range(2):
        doctree = publish_doctree(
            "# a\n\n# a\n",
            parser=Parser(),
            settings_overrides={"myst_heading_anchors": 1, "doctitle_xform": False},
        )
        assert [s["slug"] for s in doctree.findall(nodes.section)] == ["a", "a-1"]
