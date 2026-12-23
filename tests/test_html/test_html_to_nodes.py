from html import escape
from io import StringIO
from pathlib import Path
from unittest.mock import Mock

import pytest
from docutils import nodes
from docutils.core import publish_doctree
from sphinx.util.nodes import apply_source_workaround

from myst_parser.config.main import MdParserConfig
from myst_parser.mdit_to_docutils.html_to_nodes import html_to_nodes
from myst_parser.parsers.docutils_ import Parser

FIXTURE_PATH = Path(__file__).parent


@pytest.fixture()
def mock_renderer():
    def _run_directive(
        name: str,
        first_line: str,
        content: str,
        position: int,
        additional_options: dict[str, str] | None = None,
        *,
        block_text: str | None = None,
    ) -> list[nodes.Element]:
        node = nodes.Element(name=name, first=first_line, position=position)
        if additional_options:
            # Display options in the same format as the content-based fixtures.
            content = "\n".join(f":{k}: {v}" for k, v in additional_options.items())
        node += nodes.Text(content)
        return [node]

    return Mock(
        md_config=MdParserConfig(enable_extensions=["html_image", "html_admonition"]),
        document={"source": "source"},
        reporter=Mock(
            warning=Mock(return_value=nodes.system_message("warning")),
            error=Mock(return_value=nodes.system_message("error")),
        ),
        run_directive=_run_directive,
    )


@pytest.mark.param_file(FIXTURE_PATH / "html_to_nodes.md")
def test_html_to_nodes(file_params, mock_renderer, normalize_doctree_xml):
    output = nodes.container()
    output += html_to_nodes(file_params.content, line_number=0, renderer=mock_renderer)
    file_params.assert_expected(normalize_doctree_xml(output.pformat()), rstrip=True)


@pytest.mark.parametrize("strip_html_comments", [False, True])
def test_html_comments(strip_html_comments: bool) -> None:
    """Filter comments in raw HTML without changing surrounding content."""
    block = (
        "<DIV title='<!-- attribute text -->'>\n"
        "{content}\n"
        "<script>const marker = '<!-- script text -->';</script>\n"
        "</DIV>\n"
    )
    commented_block = block.format(content="<!-- first -->text<!-- second\ncomment -->")
    markdown = (
        "<!-- standalone\ncomment -->\n\n"
        "before<!-- inline comment -->after\n\n"
        f"{commented_block}\n"
        "`<!-- code sample -->`\n"
    )
    settings = {"myst_strip_html_comments": True} if strip_html_comments else {}
    doctree = publish_doctree(markdown, parser=Parser(), settings_overrides=settings)

    raw_html = [node.astext() for node in doctree.findall(nodes.raw)]
    if strip_html_comments:
        assert raw_html == [block.format(content="text")]
        assert next(doctree.findall(nodes.paragraph)).astext() == "beforeafter"
    else:
        assert raw_html == [
            "<!-- standalone\ncomment -->\n",
            "<!-- inline comment -->",
            commented_block,
        ]
    assert next(doctree.findall(nodes.literal)).astext() == "<!-- code sample -->"


@pytest.mark.parametrize(
    "alt",
    ["ordinary text", "A # sign", '"quoted" text', "First\nsecond", "  padded text  "],
)
@pytest.mark.parametrize("inline", [False, True])
def test_html_image_literal_alt(alt: str, inline: bool) -> None:
    """HTML attributes must not be interpreted as directive option syntax."""
    image = f'<img src="example.png" alt="{escape(alt, quote=True)}">'
    source = f"before {image} after\n" if inline else f"{image}\n"
    warnings = StringIO()
    document = publish_doctree(
        source,
        parser=Parser(),
        settings_overrides={
            "myst_enable_extensions": ["html_image"],
            "warning_stream": warnings,
        },
    )
    images = list(document.findall(nodes.image))
    assert len(images) == 1
    assert images[0]["alt"] == alt
    assert warnings.getvalue() == ""


@pytest.mark.parametrize(
    ("width", "height"),
    [(" 200 ", " 100 "), ("\t200px\t", "\t100px\t"), (" 50% ", " 2em ")],
)
@pytest.mark.parametrize("inline", [False, True])
def test_html_image_padded_dimensions(width: str, height: str, inline: bool) -> None:
    """Dimension values retain the whitespace normalization of directive options."""
    image = f"<img src='x.png' width='{width}' height='{height}'>"
    source = f"before {image} after\n" if inline else f"{image}\n"
    warnings = StringIO()
    document = publish_doctree(
        source,
        parser=Parser(),
        settings_overrides={
            "myst_enable_extensions": ["html_image"],
            "warning_stream": warnings,
        },
    )
    images = list(document.findall(nodes.image))
    assert len(images) == 1
    assert warnings.getvalue() == ""
    assert images[0]["width"] == width.strip()
    assert images[0]["height"] == height.strip()


@pytest.mark.parametrize("dimension", ["width", "height"])
@pytest.mark.parametrize("inline", [False, True])
def test_html_image_invalid_dimension(dimension: str, inline: bool) -> None:
    """Normalizing whitespace must not bypass dimension validation."""
    image = f"<img src='x.png' {dimension}=' invalid '>"
    source = f"before {image} after\n" if inline else f"{image}\n"
    warnings = StringIO()
    document = publish_doctree(
        source,
        parser=Parser(),
        settings_overrides={
            "myst_enable_extensions": ["html_image"],
            "warning_stream": warnings,
        },
    )
    images = list(document.findall(nodes.image))
    assert len(images) == 1
    assert dimension not in images[0]
    assert f"Invalid option value for '{dimension}'" in warnings.getvalue()
    assert "[myst.directive_option]" in warnings.getvalue()


@pytest.mark.parametrize("dimension", ["width", "height"])
@pytest.mark.parametrize("inline", [False, True])
def test_html_image_valueless_dimension(dimension: str, inline: bool) -> None:
    """A valueless dimension attribute is rejected with a warning, not a crash.

    The HTML parser gives ``<img width>`` the value None,
    which must not reach the whitespace normalization.
    """
    image = f"<img src='x.png' {dimension}>"
    source = f"before {image} after\n" if inline else f"{image}\n"
    warnings = StringIO()
    document = publish_doctree(
        source,
        parser=Parser(),
        settings_overrides={
            "myst_enable_extensions": ["html_image"],
            "warning_stream": warnings,
        },
    )
    images = list(document.findall(nodes.image))
    assert len(images) == 1
    assert dimension not in images[0]
    assert f"Invalid option value for '{dimension}'" in warnings.getvalue()
    assert "[myst.directive_option]" in warnings.getvalue()


@pytest.mark.parametrize("inline", [False, True])
def test_html_image_valueless_alt(inline: bool) -> None:
    """A valueless alt attribute gives an empty alt, not the text ``None``."""
    image = "<img src='x.png' alt>"
    source = f"before {image} after\n" if inline else f"{image}\n"
    warnings = StringIO()
    document = publish_doctree(
        source,
        parser=Parser(),
        settings_overrides={
            "myst_enable_extensions": ["html_image"],
            "warning_stream": warnings,
        },
    )
    images = list(document.findall(nodes.image))
    assert len(images) == 1
    assert images[0]["alt"] == ""
    assert warnings.getvalue() == ""


@pytest.mark.parametrize("image", ["<img src='x.png' width='10'>", "<img src='x.png'>"])
@pytest.mark.parametrize("inline", [False, True])
def test_html_image_keeps_line_in_sphinx(image: str, inline: bool) -> None:
    """An image with no alt keeps its source line through Sphinx's workaround.

    Sphinx sets the line of an image node to 0 when both its rawsource
    and its alt text are empty, so warnings about it lose their line number.
    """
    source = f"# Title\n\nbefore {image} after\n" if inline else f"# Title\n\n{image}\n"
    document = publish_doctree(
        source,
        parser=Parser(),
        settings_overrides={
            "myst_enable_extensions": ["html_image"],
            "warning_stream": StringIO(),
        },
    )
    images = list(document.findall(nodes.image))
    assert len(images) == 1
    apply_source_workaround(images[0])
    assert images[0].line == 3
