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

# Block-level elements, mapped to how many newlines they are worth. Entering or
# leaving one guarantees a new line but does not stack on top of the breaks
# already there: Anki writes one line per <div>, so `</div><div>` is a single
# newline and a blank line is spelled `<div><br></div>`. A <p> carries vertical
# margin, so it reads as a blank line either side.
BLOCK_TAGS = {
    "div": 1,
    "li": 1,
    "ul": 1,
    "ol": 1,
    "table": 1,
    "tr": 1,
    "p": 2,
    "blockquote": 2,
}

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
    kind: str  # "text" | "opaque" | "break" | "boundary" | "rule"
    start: int
    end: int
    text: str = ""
    # For "boundary": the number of newlines this element edge guarantees.
    min_lines: int = 0
    bold: bool = False
    italic: bool = False
    underline: bool = False
    # Elements open when this token was emitted, outermost first, as
    # (tag name, the source text of the opening tag). Carried so a block's
    # source slice can be rebalanced: reopen what was open at its start, close
    # what is still open at its end.
    open_tags: tuple[tuple[str, str], ...] = ()

    @property
    def containers(self) -> tuple[str, ...]:
        return tuple(name for name, _src in self.open_tags if name in BLOCK_TAGS)

    @property
    def is_blank(self) -> bool:
        return self.kind == "text" and not _visible(self.text).strip()


def _visible(text: str) -> str:
    """Text with `&nbsp;` reduced to a space, for whitespace tests only."""
    return text.replace("&nbsp;", " ").replace("\xa0", " ")


def tokenize(html: str) -> list[_Token]:
    """Flatten `html` into the token stream described in field-html.md §2."""
    tokens: list[_Token] = []
    open_stack: list[tuple[str, str]] = []  # (tag name, opening tag source)
    pos = 0
    length = len(html)

    def flags() -> dict[str, bool]:
        styles = {INLINE_TAGS[name] for name, _src in open_stack if name in INLINE_TAGS}
        return {
            "bold": "bold" in styles,
            "italic": "italic" in styles,
            "underline": "underline" in styles,
        }

    def close(name: str) -> None:
        for index in range(len(open_stack) - 1, -1, -1):
            if open_stack[index][0] == name:
                del open_stack[index]
                return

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
                    open_tags=tuple(open_stack),
                    **flags(),
                )
            )
            pos = end
            continue

        match = _TAG_RE.match(html, pos)
        if match is None:  # a stray '<' in the text
            tokens.append(
                _Token("text", pos, pos + 1, text="<", open_tags=tuple(open_stack), **flags())
            )
            pos += 1
            continue

        closing, name, _attrs = match.group(1), match.group(2).lower(), match.group(3)
        tag_end = match.end()

        if name in OPAQUE_TAGS and not closing:
            closer = html.find(f"</{name}>", tag_end)
            end = length if closer == -1 else closer + len(name) + 3
            tokens.append(
                _Token("opaque", pos, end, text=html[pos:end], open_tags=tuple(open_stack))
            )
            pos = end
        elif name in OPAQUE_VOID_TAGS:
            tokens.append(
                _Token("opaque", pos, tag_end, text=match.group(0), open_tags=tuple(open_stack))
            )
            pos = tag_end
        elif name == "br":
            tokens.append(_Token("break", pos, tag_end, open_tags=tuple(open_stack)))
            pos = tag_end
        elif name == "hr":
            tokens.append(_Token("rule", pos, tag_end, open_tags=tuple(open_stack)))
            pos = tag_end
        elif name in INLINE_TAGS:
            if closing:
                close(name)
            else:
                open_stack.append((name, match.group(0)))
            pos = tag_end
        elif name in BLOCK_TAGS:
            if closing:
                close(name)
            else:
                open_stack.append((name, match.group(0)))
            tokens.append(
                _Token(
                    "boundary",
                    pos,
                    tag_end,
                    open_tags=tuple(open_stack),
                    min_lines=BLOCK_TAGS[name],
                )
            )
            pos = tag_end
        else:
            pos = tag_end  # unknown tag: contributes nothing to the stream

    return tokens


# --------------------------------------------------------------------------
# Blocks (stage 2)
# --------------------------------------------------------------------------


def _same_formatting(a: Run, b: Run) -> bool:
    return (a.bold, a.italic, a.underline) == (b.bold, b.italic, b.underline)


def _wrap(text: str, run: Run) -> str:
    for flag, tag in (("underline", "u"), ("italic", "i"), ("bold", "b")):
        if getattr(run, flag):
            text = f"<{tag}>{text}</{tag}>"
    return text


def _render(items: list[Run | Opaque | SoftBreak]) -> str:
    out: list[str] = []
    index = 0
    while index < len(items):
        item = items[index]
        if isinstance(item, SoftBreak):
            out.append("<br>")
            index += 1
        elif isinstance(item, Opaque):
            out.append(item.raw)
            index += 1
        else:
            # Adjacent runs sharing formatting share one pair of tags.
            end = index
            texts: list[str] = []
            while (
                end < len(items)
                and isinstance(items[end], Run)
                and _same_formatting(items[end], item)
            ):
                texts.append(items[end].text)
                end += 1
            out.append(_wrap("".join(texts), item))
            index = end
    return "".join(out)


@dataclass
class Block:
    """One paragraph: runs, plus the soft line breaks between them.

    `raw` is the source this block was parsed from, rebalanced so it stands on
    its own. A block that no transition has touched is written back out from
    `raw` verbatim; a block built or edited in code has `raw` of None and is
    rebuilt from its items instead.
    """

    items: list[Run | Opaque | SoftBreak] = field(default_factory=list)
    style: str = "br"  # "br" | "div" — the container it was written in
    raw: str | None = None

    def html(self) -> str:
        """This block as field HTML, wrapper included."""
        if self.raw is not None:
            return self.raw
        rendered = _render(self.items)
        return f"<div>{rendered}</div>" if self.style == "div" else rendered

    def rewritten(self, items: list[Run | Opaque | SoftBreak]) -> Block:
        """A copy with new contents, which will therefore be rebuilt, not copied."""
        return Block(items=list(items), style=self.style)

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

    def html(self) -> str:
        """The whole field: one blank line between each pair of blocks.

        What spells a blank line depends on both neighbours, because a block
        element already carries a newline of its own — see `_separator`.
        """
        if not self.blocks:
            return ""
        out = [self.blocks[0].html()]
        for previous, block in zip(self.blocks, self.blocks[1:]):
            out.append(_separator(previous, block))
            out.append(block.html())
        return "".join(out)


def _separator(previous: Block, block: Block) -> str:
    """Markup worth exactly two newlines between these two blocks.

    Each side that is wrapped in a `<div>` already contributes one newline, so
    the separator only has to make up the difference:

        plain  -> plain   `<br><br>`
        plain  -> div     `<br><br>`          (the div opening adds nothing)
        div    -> plain   `<br>`              (the div closing is the 1st)
        div    -> div     `<div><br></div>`

    The plain -> div case could equally be written `<div><br></div>`; `<br><br>`
    is chosen because that is how Anki spells it, so a note that arrived that
    way goes back out unchanged.
    """
    if previous.style == "div":
        return "<div><br></div>" if block.style == "div" else "<br>"
    return "<br><br>"


def _item_for(token: _Token) -> Run | Opaque:
    if token.kind == "opaque":
        return Opaque(token.text)
    return Run(token.text, token.bold, token.italic, token.underline)


def _rebalanced_source(html: str, first: _Token, last: _Token) -> str:
    """`html` between two tokens, with unbalanced tags reopened and closed.

    A block can begin inside tags opened before it (`<b>These devices</b>…`) and
    end inside tags closed after it (`<b>this value<br></b>`). Reopening the
    first and closing the second makes the slice stand alone. When neither is
    needed the result is the original characters, unchanged.
    """
    prefix = "".join(source for _name, source in first.open_tags)
    suffix = "".join(f"</{name}>" for name, _source in reversed(last.open_tags))
    return prefix + html[first.start : last.end] + suffix


def parse(html: str) -> Doc:
    """Parse field HTML into blocks."""
    doc = Doc()
    current: Block | None = None
    spans: list[list[_Token]] = []
    pending_newlines = 0

    for token in tokenize(html):
        if token.kind == "rule":
            current, pending_newlines = None, 0
            continue
        if token.kind == "break":
            pending_newlines += 1
            continue
        if token.kind == "boundary":
            # Guarantees a new line; does not add one if we are already on a
            # fresh line. `</div><div>` is one newline, `<div><br></div>` two.
            pending_newlines = max(pending_newlines, token.min_lines)
            continue
        if token.is_blank and (pending_newlines or current is None):
            # Whitespace between breaks does not interrupt the run of breaks,
            # and whitespace before a block's first content is dropped.
            continue

        if current is None or pending_newlines >= 2:
            style = "div" if token.containers else "br"
            current = Block(style=style)
            doc.blocks.append(current)
            spans.append([])
        elif pending_newlines == 1:
            current.items.append(SoftBreak())
        pending_newlines = 0
        current.items.append(_item_for(token))
        spans[-1].append(token)

    for block, tokens in zip(doc.blocks, spans):
        block.raw = _rebalanced_source(html, tokens[0], tokens[-1])

    return doc
