# anki-addon

A custom [Anki](https://apps.ankiweb.net/) add-on. Requires Anki 26 or later
(Qt6); developed against 26.08.1.

**Smart Edit** — one keystroke in the editor that rewrites the current note into
its next form (front/back → cloze, splitting extra info onto its own cards,
splitting long cloze notes), with a review dialog before anything is written.

- [`spec.md`](spec.md) — the requirements
- [`docs/proposal.md`](docs/proposal.md) — architecture, transition rules, milestones, open questions
- [`docs/proposal_responses.md`](docs/proposal_responses.md) — decisions on the first draft, plus real note samples
- [`docs/field-html.md`](docs/field-html.md) — what field HTML actually looks like and how it is parsed
- [`docs/anki-api-notes.md`](docs/anki-api-notes.md) — Anki API facts this design depends on, with source references

## Layout

| Path | Purpose |
| --- | --- |
| `src/` | The add-on package itself — this is the folder Anki loads. |
| `src/__init__.py` | Entry point; Anki imports it at startup. |
| `src/manifest.json` | Add-on metadata (name, version, minimum Anki version). |
| `src/config.json` | Default user config, editable in Anki via Tools → Add-ons → Config. |
| `src/config.md` | Help text shown next to the config editor. |
| `tools/link.ps1` | Symlinks `src/` into your Anki add-ons folder for live development. |
| `src/core/` | The rules, importing nothing from Anki — testable with plain pytest. |
| `src/anki_io.py`, `src/ui/` | The shell: everything that touches the collection or Qt. |
| `tools/build.ps1` | Packages `src/` into `dist/smart_edit.ankiaddon` for distribution. |

## Development

Anki ships its own Python, so the add-on runs against Anki's bundled `anki`/`aqt`.
Installing them locally is only for editor autocompletion and tests:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

Link the source folder into Anki (run with Anki closed; symlink creation needs
Windows Developer Mode or an elevated shell):

```powershell
.\tools\link.ps1
```

Restart Anki after every code change — add-ons are imported once at startup.

## Tests

`src/core/` imports nothing from Anki, so its tests run against plain Python:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

The fixtures in `tests/samples.py` are real note HTML, copied verbatim from
[`docs/proposal_responses.md`](docs/proposal_responses.md).

## Building a release

```powershell
.\tools\build.ps1
```

Produces `dist/smart_edit.ankiaddon`, installable via Tools → Add-ons → Install
from file, or uploadable to AnkiWeb.

## License

MIT — see [LICENSE](LICENSE).
