"""Markdown images whose file names markdown-it percent-encodes."""

import pytest


@pytest.mark.parametrize(
    "files,destination,expected",
    [
        (["fünf.png"], "fünf.png", "fünf.png"),
        (["my pic.png"], "my%20pic.png", "my pic.png"),
        (["my pic.png"], "<my pic.png>", "my pic.png"),
        (["my pic.png"], "/my%20pic.png", "my pic.png"),
        # a file named as written takes precedence
        (["lit%20eral.png", "lit eral.png"], "lit%20eral.png", "lit%20eral.png"),
    ],
)
def test_image_file_name(sphinx_doctree, files, destination, expected):
    sphinx_doctree.set_conf({"extensions": ["myst_parser"]})
    for name in files:
        sphinx_doctree.srcdir.joinpath(name).write_bytes(b"")
    result = sphinx_doctree(f"# Title\n\n![a]({destination})\n", "index.md")

    assert not result.warnings
    assert list(result.env.images) == [expected]


def test_image_missing_file(sphinx_doctree):
    sphinx_doctree.set_conf({"extensions": ["myst_parser"]})
    result = sphinx_doctree("# Title\n\n![a](no%20file.png)\n", "index.md")

    assert "image file not readable: no%20file.png" in result.warnings
