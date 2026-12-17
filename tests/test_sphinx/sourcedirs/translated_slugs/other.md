---
myst:
  enable_extensions: [dollarmath]
  footnote_transition: false
  html_meta:
    description: Other page
---
# Other

## Alpha

## Beta

```{admonition} Gamma
Text.
```

Math $x^2$ here[^1].

```{eval-rst}
.. include:: part.md
   :parser: myst_parser.sphinx_
```

Also $y$ here.

[^1]: A footnote.
