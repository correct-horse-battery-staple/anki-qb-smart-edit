"""Field HTML <-> block document model.

The specification this implements is docs/field-html.md; read that first. The
short version: flatten the HTML into a flat token stream *before* looking for
block boundaries, because the breaks that separate two blocks can sit on
opposite sides of a closing tag (`<b>this value<br></b><br>`), which defeats any
rule based on adjacent tags or on the element tree.

Nothing here imports anki or aqt, and nothing here knows what a cloze is.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Inline tags, mapped to the formatting flag they set. `<strong>`/`<em>` are
# defensive: no sample uses them, but Anki's own toolbar recognises them.
INLINE_TAGS = {
    "b": "bold",
    "strong": "bold",
    "i": "italic",
    "em": "italic",
    "u": "underline",
}

# Entering or leaving one of these is a break.
BLOCK_TAGS = {"div", "p", "li", "ul", "ol", "blockquote", "table", "tr"}

# Captured whole and never looked inside.
OPAQUE_TAGS = {"anki-mathjax"}
OPAQUE_VOID_TAGS = {"img"}

_TAG_RE = re.compile(r"<(/?)([a-zA-Z][a-zA-Z0-9-]*)([^>]*)>")


# --------------------------------------------------------------------------
# Runs — what a block is made of
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Run:
    """A stretch of text carrying the inline formatting that was in scope."""

    text: str
    bold: bool = False
    italic: bool = False
    underline: bool = False


@dataclass(frozen=True)
class Opaque:
    """Markup we pass through untouched: MathJax, images, anything unrecognised."""

    raw: str

    @property
    def text(self) -> str:
        return ""

    bold = italic = underline = False


@dataclass(frozen=True)
class SoftBreak:
    """A single `<br>`: a line break *inside* a block."""


# --------------------------------------------------------------------------
# Tokens — the flat stream (stage 1)
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class _Token:
    kind: str  # "text" | "opaque" | "break" | "rule"
    start: int
    end: int
    text: str = ""
    bold: bool = False
    italic: bool = False
    underline: bool = False
    # Block-level elements open when this token was emitted, outermost first.
    containers: tuple[str, ...] = ()

    @property
    def is_blank(self) -> bool:
        return self.kind == "text" and not _visible(self.text).strip()


def _visible(text: str) -> str:
    """Text with `&nbsp;` reduced to a space, for whitespace tests only."""
    return text.replace("&nbsp;", " ").replace("\xa0", " ")


def tokenize(html: str) -> list[_Token]:
    """Flatten `html` into the token stream described in field-html.md §2."""
    tokens: list[_Token] = []
    formatting: list[str] = []  # open inline tags
    containers: list[str] = []  # open block-level tags
    pos = 0
    length = len(html)

    def flags() -> dict[str, bool]:
        open_tags = {INLINE_TAGS[t] for t in formatting}
        return {
            "bold": "bold" in open_tags,
            "italic": "italic" in open_tags,
            "underline": "underline" in open_tags,
        }

    while pos < length:
        if html[pos] != "<":
            end = html.find("<", pos)
            end = length if end == -1 else end
            tokens.append(
                _Token(
                    "text",
                    pos,
                    end,
                    text=html[pos:end],
                    containers=tuple(containers),
                    **flags(),
                )
            )
            pos = end
            continue

        match = _TAG_RE.match(html, pos)
        if match is None:  # a stray '<' in the text
            tokens.append(
                _Token("text", pos, pos + 1, text="<", containers=tuple(containers), **flags())
            )
            pos += 1
            continue

        closing, name, _attrs = match.group(1), match.group(2).lower(), match.group(3)
        tag_end = match.end()

        if name in OPAQUE_TAGS and not closing:
            close = html.find(f"</{name}>", tag_end)
            end = length if close == -1 else close + len(name) + 3
            tokens.append(
                _Token("opaque", pos, end, text=html[pos:end], containers=tuple(containers))
            )
            pos = end
        elif name in OPAQUE_VOID_TAGS:
            tokens.append(
                _Token("opaque", pos, tag_end, text=match.group(0), containers=tuple(containers))
            )
            pos = tag_end
        elif name == "br":
            tokens.append(_Token("break", pos, tag_end, containers=tuple(containers)))
            pos = tag_end
        elif name == "hr":
            tokens.append(_Token("rule", pos, tag_end, containers=tuple(containers)))
            pos = tag_end
        elif name in INLINE_TAGS:
            if closing:
                if name in formatting:
                    formatting.reverse()
                    formatting.remove(name)
                    formatting.reverse()
            else:
                formatting.append(name)
            pos = tag_end
        elif name in BLOCK_TAGS:
            if closing:
                if name in containers:
                    containers.reverse()
                    containers.remove(name)
                    containers.reverse()
            else:
                containers.append(name)
            # Entering or leaving a block-level element is a break either way.
            tokens.append(_Token("break", pos, tag_end, containers=tuple(containers)))
            pos = tag_end
        else:
            pos = tag_end  # unknown tag: contributes nothing to the stream

    return tokens


# --------------------------------------------------------------------------
# Blocks (stage 2)
# --------------------------------------------------------------------------


@dataclass
class Block:
    """One paragraph: runs, plus the soft line breaks between them."""

    items: list[Run | Opaque | SoftBreak] = field(default_factory=list)
    style: str = "br"  # "br" | "div" — the container it was written in

    @property
    def runs(self) -> list[Run | Opaque]:
        return [i for i in self.items if not isinstance(i, SoftBreak)]

    @property
    def lines(self) -> list[str]:
        lines, current = [], []
        for item in self.items:
            if isinstance(item, SoftBreak):
                lines.append("".join(current))
                current = []
            else:
                current.append(item.text)
        lines.append("".join(current))
        return lines

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


@dataclass
class Doc:
    """A parsed field: its blocks, in order."""

    blocks: list[Block] = field(default_factory=list)

    @property
    def style(self) -> str:
        """The container style most of the blocks were written in."""
        divs = sum(1 for b in self.blocks if b.style == "div")
        return "div" if divs * 2 > len(self.blocks) else "br"


def _item_for(token: _Token) -> Run | Opaque:
    if token.kind == "opaque":
        return Opaque(token.text)
    return Run(token.text, token.bold, token.italic, token.underline)


def parse(html: str) -> Doc:
    """Parse field HTML into blocks."""
    doc = Doc()
    current: Block | None = None
    pending_breaks = 0

    for token in tokenize(html):
        if token.kind == "rule":
            current, pending_breaks = None, 0
            continue
        if token.kind == "break":
            pending_breaks += 1
            continue
        if token.is_blank and (pending_breaks or current is None):
            # Whitespace between breaks does not interrupt the run of breaks,
            # and whitespace before a block's first content is dropped.
            continue

        if current is None or pending_breaks >= 2:
            style = "div" if token.containers else "br"
            current = Block(style=style)
            doc.blocks.append(current)
        elif pending_breaks == 1:
            current.items.append(SoftBreak())
        pending_breaks = 0
        current.items.append(_item_for(token))

    return doc
