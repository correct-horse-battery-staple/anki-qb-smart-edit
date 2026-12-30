# QB Smart Edit for Anki

A tool for handling three common workflows:

1. transform a front/back card into a cloze
2. create new front/back cards using extra information on the back of an existing one
3. split a cloze

One keystroke that rewrites the note in front of you into its next form —
front/back into cloze, extra information split onto its own cards, a long cloze
note split into several — with a review dialog before anything is written.

Requires **Anki 26.1 or later**.

<!-- TODO: screenshot of the review dialog -->

## Install

- **From AnkiWeb:** *Tools → Add-ons → Get Add-ons…* and enter the code from the
  [AnkiWeb page](https://ankiweb.net/shared/addons). <!-- TODO: link + code once listed -->
- **From a file:** download `smart_edit.ankiaddon` from the
  [Releases](https://github.com/correct-horse-battery-staple/anki-qb-smart-edit/releases) page, then *Tools → Add-ons → Install from file…*.

Restart Anki afterwards.

## Use

In the editor (Browse, Add, or Edit Current), press **`Ctrl+Shift+E`** or click
the **SE** button. During review the same shortcut works on the current card.

QB Smart Edit works out which rewrite applies. If more than one does, it asks
which. A review dialog then shows every note the rewrite would produce:

- step through the results with the arrows,
- edit any of them in Anki's own editor,
- merge a result with its neighbour, or unmerge it again,
- **OK** to write, or **Cancel** to leave everything as it was.

A small badge in the corner of the editor shows whether anything applies to the
current note; hover it for the reason.

**Undo:** each apply is a single undo step — *Edit → Undo QB Smart Edit*.
Rewritten and new notes are tagged `smart-edit::t1` etc., so
`tag:smart-edit::*` in the browser finds everything QB Smart Edit has touched.

> **Back up first.** QB Smart Edit changes notetypes, adds notes, moves card
> scheduling between cards and removes cards it has emptied. It is undoable and
> every change goes through the review dialog, but try it on a few notes — or on
> a copy of your profile — before using it widely.

## How it works

A *paragraph* is a blank line or a `<hr>`. A single line break stays inside its
paragraph.

### T1 — front/back → cloze

Needs at least one **bold** run on the front. The first bold run is the
"pronoun" standing in for the answer: it becomes the cloze's hint, the back
becomes the cloze, and any <u>underlined</u> text is clozed too.

```
Front:  <b>This theorem</b> states that two connected graphs are isomorphic
        iff their line graphs are, except in one case
Back:   Whitney graph isomorphism theorem

  →  {{c1::Whitney graph isomorphism theorem::This theorem}} states that ...
```

### T2 — split extra information off the back

Needs a back with more than one paragraph. The first paragraph is the answer;
each later paragraph becomes its own front/back card, with that paragraph on
the front and the answer on the back. The original keeps just the answer.

```
Front: <question>
Back:  Carolee Schneemann (1964)

       extra fact A

       extra fact B

  →  original: <question> / Carolee Schneemann (1964)
  →  new:      extra fact A / Carolee Schneemann (1964)
  →  new:      extra fact B / Carolee Schneemann (1964)
```

### T3 — split a long cloze note

Needs a cloze note with at least three paragraphs. The first paragraph is the
**key fact**; each later paragraph becomes its own note, paired with the key fact
for context, and cloze numbers are recalculated on every note.

```
{{c1::Ronald Fisher}} wrote The Design of Experiments (1935)

introduced the {{c2::null hypothesis}}

devised the {{c3::exact}} test, which uses the {{c4::hypergeometric}} distribution

  →  {{c1::Ronald Fisher}} wrote ...        (the original note, keeps its cards)
     introduced the {{c2::null hypothesis}}

  →  Ronald Fisher wrote ...                (a new note; key fact as context)
     devised the {{c1::exact}} test, which uses the {{c2::hypergeometric}} distribution
```

- The original note becomes the first result and keeps its id and scheduling.
- Each fact's scheduling (due date, interval, ease, reps, lapses, suspended or
  buried) moves with it to the note it ends up on. Its Card Info review log does
  not, and neither does FSRS memory state (stability and difficulty), so FSRS
  users should expect moved cards' next intervals to be less tailored at first.
- A paragraph with no cloze of its own rides along with the one before it.
- A new note that asks only one thing of its own keeps the key fact clozed too,
  as a fresh card.

## Configuration

*Tools → Add-ons → QB Smart Edit → Config.* Every option is described next to the
editor ([`src/config.md`](src/config.md)). The ones most people change:

| Option | Default | |
| --- | --- | --- |
| `shortcut` | `Ctrl+Shift+E` | |
| `cloze_notetype` | `Cloze` | notetype T1 converts to |
| `field_roles` | `Front`/`Back`, `Text`/`Back Extra` | map your own field names |
| `enable_in_reviewer` | `true` | |
| `t3.min_blocks` | `3` | paragraphs needed before T3 applies |

## Development

`src/` is the add-on package Anki loads. `src/core/` holds all the rewrite rules
and imports nothing from Anki, so it is tested with plain pytest;
`src/anki_io.py` and `src/ui/` are the thin shell that touches the collection
and Qt.

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest
```

Link `src/` into Anki's add-ons folder for live development (Anki closed;
Windows needs Developer Mode or an elevated shell for symlinks), then restart
Anki after each change:

```sh
python tools/link.py
```

Build the release package into `dist/smart_edit.ankiaddon`:

```sh
python tools/build.py
```

Pushing a `v*` tag runs the tests, builds, and attaches the package to a GitHub
release.

To add a transition, implement the `Transition` protocol in
`src/core/transition.py`, put it in `src/core/transitions/`, and register it in
`src/core/transitions/__init__.py`.

## License

MIT — see [LICENSE](LICENSE).
