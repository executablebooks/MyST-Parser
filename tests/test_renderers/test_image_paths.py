from __future__ import annotations

from docutils import nodes
from docutils.core import publish_doctree
from sphinx_pytest.plugin import CreateDoctree

from myst_parser.parsers.docutils_ import Parser


def _image_uris(doctree) -> list[str]:
    return [node["uri"] for node in doctree.findall(nodes.image)]


def test_sphinx_decodes_percent_encoded_image_paths(sphinx_doctree: CreateDoctree):
    sphinx_doctree.set_conf({"extensions": ["myst_parser"]})
    sphinx_doctree.srcdir.joinpath("fünf.png").write_bytes(b"png")
    sphinx_doctree.srcdir.joinpath("my pic.png").write_bytes(b"png")
    sphinx_doctree.srcdir.joinpath("lit%20eral.png").write_bytes(b"png")

    result = sphinx_doctree(
        "![a](fünf.png)\n\n"
        "![b](my%20pic.png)\n\n"
        "![c](<my pic.png>)\n\n"
        "![d](lit%20eral.png)\n\n"
        "![missing](no%20such%20img.png)\n",
        "index.md",
    )

    assert _image_uris(result.doctrees["index"]) == [
        "fünf.png",
        "my pic.png",
        "my pic.png",
        "lit%20eral.png",
        "no%20such%20img.png",
    ]
    assert "image.not_readable" in result.warnings
    assert "f%C3%BCnf" not in result.warnings
    assert "my%20pic" not in result.warnings


def test_docutils_preserves_percent_encoded_image_uri():
    doctree = publish_doctree(
        "![b](my%20pic.png)\n",
        parser=Parser(),
    )
    assert _image_uris(doctree) == ["my%20pic.png"]
