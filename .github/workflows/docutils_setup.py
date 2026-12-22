#!/usr/bin/env python3
"""Script to convert package setup to myst-docutils."""

import sys

import tomlkit


def modify_toml(content: str) -> str:
    """Modify `pyproject.toml`."""
    doc = tomlkit.parse(content)

    # change name of package
    doc["project"]["name"] = "myst-docutils"

    # move the dependency on sphinx to an extra;
    # docutils stays a dependency, but with only its lower bound,
    # so that new (and pre-release) docutils versions stay installable
    dependencies = []
    sphinx_extra = []
    for dep in doc["project"]["dependencies"]:
        if dep.startswith("sphinx"):
            sphinx_extra.append(dep)
        elif dep.startswith("docutils"):
            lower = dep.split(",")[0]
            if not lower.startswith("docutils>="):
                raise ValueError(f"expected a lower bound first: {dep!r}")
            dependencies.append(lower)
        else:
            dependencies.append(dep)
    doc["project"]["dependencies"] = dependencies
    doc["project"]["optional-dependencies"]["sphinx"] = sphinx_extra

    return tomlkit.dumps(doc)


def modify_readme(content: str) -> str:
    """Modify README.md."""
    content = content.replace("myst-parser", "myst-docutils")
    content = content.replace(
        "# MyST-Parser",
        "# MyST-Parser\n\nNote: myst-docutils is identical to myst-parser, "
        "but without installation requirements on sphinx",
    )
    content = content.replace("myst-docutils.readthedocs", "myst-parser.readthedocs")
    content = content.replace(
        "readthedocs.org/projects/myst-docutils", "readthedocs.org/projects/myst-parser"
    )
    return content


if __name__ == "__main__":
    project_path = sys.argv[1]
    readme_path = sys.argv[2]
    with open(project_path) as f:
        content = f.read()
    content = modify_toml(content)
    with open(project_path, "w") as f:
        f.write(content)
    with open(readme_path) as f:
        content = f.read()
    content = modify_readme(content)
    with open(readme_path, "w") as f:
        f.write(content)
