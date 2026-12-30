# Changelog

## 0.1.0 — unreleased

First public release.

- **Front/back → cloze (T1).** The first bold run is the "pronoun"; it becomes
  the hint, the back becomes the cloze, and underlined text is clozed too.
- **Split extra info off the back (T2).** Each extra paragraph on the back
  becomes its own front/back note, paired with the answer.
- **Split a long cloze note (T3).** The first paragraph is the key fact; each
  later paragraph becomes its own note, with cloze numbers recalculated. Card
  scheduling moves with each fact (not the review log or FSRS memory state), and cards left empty on the original are removed.
- Review dialog before anything is written: step through results, edit them in
  Anki's own editor, merge or unmerge results.
- Works from the editor (button or `Ctrl+Shift+E`) and during review.
- Editor badge showing whether a rewrite applies to the current note.
- Every change is one undo step (*Edit → Undo QB Smart Edit*).
