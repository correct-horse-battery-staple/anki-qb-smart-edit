## QB Smart Edit

**shortcut** — the key that offers a rewrite, in the editor and (if enabled)
during review. `Ctrl+E` is not available: Anki uses it for *Add Notes* in the
browser and *Export* in the main window.

**enable_in_reviewer** — whether the shortcut also works while reviewing.

**reviewer_after_apply** — what the reviewer does once a change is applied:
`redisplay` shows the current card again from the question side, `advance` moves
to the next card. Either way the card's scheduling is untouched.

**show_indicator** — the small badge in the editor showing whether anything
applies to the note in front of you.

**cloze_notetype** — the notetype front/back notes are converted to.

**field_roles** — which field plays which role, per notetype. `*` is the
fallback for any notetype not listed. A role whose field the notetype does not
have is ignored, and an unlisted cloze notetype falls back to its first field
for `text` and its second for `extra`.

**marker_tags** — notes this add-on writes are tagged `smart-edit::t3` and so
on, so `tag:smart-edit::*` finds everything it has touched. `tag_replaced`
controls whether the rewritten original is tagged as well as the new notes.

A paragraph break is a blank line, or a `<hr>`. A *single* line break stays
inside the paragraph — so an answer written over two lines is one answer, not
two cards.

### Per-transition settings

**t1.extra_bold** — what to do with bold text after the first bolded run, which
is the pronoun. `cloze` makes each one a cloze of its own; `ignore` leaves them
bold and untouched. Underlined text is clozed either way.

**t1.back_tail** — where the rest of a multi-line back goes. `back_extra` puts
the first line in the cloze and the rest in Back Extra; `cloze` folds the whole
back into the cloze, line breaks and all.

**t2.split_long_blocks** — whether a long paragraph of extra information is
broken into several cards instead of one. Off by default. When on, the split is
on the paragraph's own line breaks, so a long paragraph written as one unbroken
sentence stays a single card. The answer itself is never split.

**t2.long_block_chars** — how many characters counts as long.

**t3.min_blocks** — how many paragraphs a cloze note needs before it can be
split.

### Troubleshooting

**debug_menu** — adds *Tools → QB Smart Edit: show field HTML*, which shows the raw
HTML of the card being reviewed. Handy when reporting a note that QB Smart Edit
handles wrongly. Takes effect after restarting Anki.
