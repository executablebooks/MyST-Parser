"""Links to documents that are symlinks, or that are reached through a symlink."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from bs4 import BeautifulSoup


@pytest.fixture
def _build(make_app):
    """Build a project with the html builder, return (warnings, <page>.html)."""

    def _inner(srcdir: Path, outdir: Path, page: str = "index") -> tuple[str, str]:
        app = make_app("html", srcdir=srcdir, builddir=outdir, freshenv=True)
        app.build()
        return app.warning.getvalue(), (app.outdir / f"{page}.html").read_text(
            encoding="utf-8"
        )

    return _inner


def _hrefs(html: str, text: str) -> list[str]:
    """Return the targets of the links whose text is ``text``."""
    soup = BeautifulSoup(html, "html.parser")
    return [str(a["href"]) for a in soup.find_all("a") if a.get_text() == text]


def _symlink(target: str, link: Path, *, directory: bool = False) -> None:
    """Create a symlink, or skip the test where symlinks are not available."""
    try:
        os.symlink(target, link, target_is_directory=directory)
    except (OSError, NotImplementedError):  # pragma: no cover
        pytest.skip("symlinks are not available")


@pytest.mark.parametrize(
    "link",
    [
        pytest.param("linked.md#target-section", id="relative-path"),
        pytest.param("project:linked.md#target-section", id="project-scheme"),
        pytest.param("/linked.md#target-section", id="root-relative"),
    ],
)
def test_link_to_symlinked_doc_outside_srcdir(_build, tmp_path: Path, link: str):
    """A link to a document that is a symlink to a file outside the source
    directory resolves to the document, rather than to the symlink target.
    """
    docs = tmp_path / "project" / "docs"
    docs.mkdir(parents=True)
    (tmp_path / "project" / "README.md").write_text(
        "# Readme\n\n## Target section\n\ntext\n", encoding="utf-8"
    )
    _symlink(os.path.join("..", "README.md"), docs / "linked.md")
    (docs / "conf.py").write_text(
        'extensions = ["myst_parser"]\nmyst_heading_anchors = 3\n', encoding="utf-8"
    )
    (docs / "index.md").write_text(
        f"# Index\n\n[Section title]({link})\n\n```{{toctree}}\nlinked\n```\n",
        encoding="utf-8",
    )

    warnings, index_html = _build(docs, tmp_path / "_build")

    assert "Unknown source document" not in warnings
    assert "Could not find document" not in warnings
    assert 'href="linked.html#target-section"' in index_html


def _alias_project(
    docs: Path, links: str, conf: str = "", toctree: str = "real"
) -> None:
    """A project with ``real.md`` and ``alias.md``, a symlink to it."""
    docs.mkdir(parents=True)
    (docs / "real.md").write_text(
        "# Real\n\n## Real section\n\ntext\n", encoding="utf-8"
    )
    _symlink("real.md", docs / "alias.md")
    (docs / "conf.py").write_text(
        'extensions = ["myst_parser"]\nmyst_heading_anchors = 2\n' + conf,
        encoding="utf-8",
    )
    (docs / "index.md").write_text(
        f"# Index\n\n{links}\n\n```{{toctree}}\n{toctree}\n```\n",
        encoding="utf-8",
    )


def test_link_to_excluded_symlink_resolves_to_its_target(_build, tmp_path: Path):
    """A symlink to another document that is itself excluded is not a document,
    so a link to it resolves to the document it points to (as before symlinks
    were handled).
    """
    docs = tmp_path / "docs"
    _alias_project(
        docs,
        "[f](alias.md#real-section)\n\n[g](project:alias.md)",
        conf='exclude_patterns = ["alias.md"]\n',
    )

    warnings, index_html = _build(docs, tmp_path / "_build")

    assert "Unknown source document" not in warnings
    assert "Could not find document" not in warnings
    assert _hrefs(index_html, "f") == ["real.html#real-section"]
    assert _hrefs(index_html, "g") == ["real.html"]


def test_link_to_included_symlink_keeps_resolving_to_its_target(_build, tmp_path: Path):
    """When both a symlink and the document it points to are documents,
    a link to the symlink keeps resolving to the document it points to,
    so a link that already worked does not change.
    """
    docs = tmp_path / "docs"
    _alias_project(
        docs,
        "[al](alias.md)\n\n[al2](alias.md#real-section)",
        toctree="real\nalias",
    )

    warnings, index_html = _build(docs, tmp_path / "_build")

    assert "Unknown source document" not in warnings
    assert _hrefs(index_html, "al") == ["real.html"]
    assert _hrefs(index_html, "al2") == ["real.html#real-section"]


def _symlinked_dir_project(tmp_path: Path, links: str) -> Path:
    """A project whose ``sub`` directory is a symlink to a directory outside it."""
    outside = tmp_path / "outside"
    (outside / "dirdocs").mkdir(parents=True)
    (outside / "data.csv").write_text("a,b\n", encoding="utf-8")
    (outside / "dirdocs" / "page.md").write_text(
        f"# Page\n\n{links}\n", encoding="utf-8"
    )
    docs = tmp_path / "docs"
    docs.mkdir()
    _symlink(os.path.join("..", "outside", "dirdocs"), docs / "sub", directory=True)
    (docs / "conf.py").write_text('extensions = ["myst_parser"]\n', encoding="utf-8")
    (docs / "index.md").write_text(
        "# Index\n\n```{toctree}\nsub/page\n```\n", encoding="utf-8"
    )
    return docs


def test_link_out_of_symlinked_directory(_build, tmp_path: Path):
    """A link from a document in a symlinked directory to a document
    outside that directory resolves within the source directory.
    """
    docs = _symlinked_dir_project(tmp_path, "[back](../index.md)")

    warnings, page_html = _build(docs, tmp_path / "_build", "sub/page")

    assert "Unknown source document" not in warnings
    assert "myst.xref_missing" not in warnings
    assert _hrefs(page_html, "back") == ["../index.html"]


def test_download_link_out_of_symlinked_directory(_build, tmp_path: Path):
    """A link to a file (not a document) from a symlinked directory
    stays a download link of the file the symlink leads to.
    """
    docs = _symlinked_dir_project(tmp_path, "[dl](../data.csv)")
    if not (docs / "sub" / ".." / "data.csv").resolve().is_file():
        # Windows applies `..` before following symlinks (as `ntpath.realpath` does),
        # so `../data.csv` is the source directory's own `data.csv`
        pytest.skip("`..` is not applied after following symlinks")

    warnings, page_html = _build(docs, tmp_path / "_build", "sub/page")

    assert "myst.xref_missing" not in warnings
    [href] = _hrefs(page_html, "dl")
    assert href.startswith("../_downloads/")
    assert href.endswith("/data.csv")


def test_link_with_different_case_to_document(_build, tmp_path: Path):
    """Where the real path of a file is spelled as on disk (Windows),
    a link whose case differs from the file name (``Other.md`` for ``other.md``)
    keeps resolving to the document.
    """
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "other.md").write_text("# Other\n", encoding="utf-8")
    probe = docs / "Other.md"
    if not probe.exists() or probe.resolve().name != "other.md":
        pytest.skip("needs a file system whose real path canonicalises case")
    (docs / "conf.py").write_text('extensions = ["myst_parser"]\n', encoding="utf-8")
    (docs / "index.md").write_text(
        "# Index\n\n[x](Other.md)\n\n```{toctree}\nother\n```\n",
        encoding="utf-8",
    )

    warnings, index_html = _build(docs, tmp_path / "_build")

    assert "Unknown source document" not in warnings
    assert _hrefs(index_html, "x") == ["other.html"]
