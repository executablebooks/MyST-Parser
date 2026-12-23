Basic note:
.
::: {note}
*hallo*
:::
.
<document source="<src>/index.md">
    <note>
        <paragraph>
            <emphasis>
                hallo
.

Admonition with options:
.
::: {admonition} A **title**
:class: other

*hallo*
:::
.
<document source="<src>/index.md">
    <admonition classes="other">
        <title>
            A
            <strong>
                title
        <paragraph>
            <emphasis>
                hallo
.

empty name:
.
:::
This is **content**
:::
.
<document source="<src>/index.md">
    <container is_div="True">
        <paragraph>
            This is
            <strong>
                content
.

has name:
.
:::name
This is **content**
:::
.
<document source="<src>/index.md">
    <container classes="name" is_div="True">
        <paragraph>
            This is
            <strong>
                content
.

eval-rst directive:
.
:::{eval-rst}
Some `RST <https://docutils.sourceforge.io/rst.html>`_
:::
.
<document source="<src>/index.md">
    <paragraph>
        Some
        <reference name="RST" refuri="https://docutils.sourceforge.io/rst.html">
            RST
        <target ids="rst" names="rst" refuri="https://docutils.sourceforge.io/rst.html">
.
