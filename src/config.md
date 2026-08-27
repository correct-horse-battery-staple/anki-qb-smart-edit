## Smart Edit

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

**block_separators** — what separates one paragraph from the next. A `<hr>`, or
a blank line (two consecutive line breaks). A *single* line break stays inside
the paragraph.

**marker_tags** — notes this add-on writes are tagged `smart-edit::t3` and so
on, so `tag:smart-edit::*` finds everything it has touched. `tag_replaced`
controls whether the rewritten original is tagged as well as the new notes.

**t1**, **t2**, **t3** — per-transition settings. `t3.min_blocks` is how many
paragraphs a cloze note needs before it can be split.
