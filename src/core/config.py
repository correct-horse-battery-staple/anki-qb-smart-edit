"""config.json, read into something typed.

Lives in `core/` because it imports nothing from Anki: the shell hands it the
dict Anki loaded, and everything below can be tested without a collection.
The defaults here and the defaults in `src/config.json` must agree.
"""

from __future__ import annotations

from typing import Any

from .note_view import ROLES, FieldRoles

DEFAULTS: dict[str, Any] = {
    "shortcut": "Ctrl+Shift+E",
    "enable_in_reviewer": True,
    "reviewer_after_apply": "redisplay",
    "show_indicator": True,
    "cloze_notetype": "Cloze",
    "field_roles": {
        "*": {"front": "Front", "back": "Back"},
        "Cloze": {"text": "Text", "extra": "Back Extra"},
    },
    "marker_tags": {"enabled": True, "prefix": "smart-edit", "tag_replaced": True},
    "t1": {"extra_bold": "cloze", "back_tail": "back_extra"},
    "t2": {"split_long_blocks": False, "long_block_chars": 200},
    "t3": {"min_blocks": 3},
    "debug_menu": False,
}


class Config:
    """Typed access to the add-on's configuration, with defaults filled in."""

    def __init__(self, raw: dict[str, Any] | None = None) -> None:
        self.raw = raw or {}

    def _get(self, key: str) -> Any:
        return self.raw.get(key, DEFAULTS[key])

    def _section(self, key: str) -> dict[str, Any]:
        return {**DEFAULTS[key], **self.raw.get(key, {})}

    # --- plain settings ----------------------------------------------------

    @property
    def shortcut(self) -> str:
        return self._get("shortcut")

    @property
    def enable_in_reviewer(self) -> bool:
        return self._get("enable_in_reviewer")

    @property
    def reviewer_after_apply(self) -> str:
        return self._get("reviewer_after_apply")

    @property
    def show_indicator(self) -> bool:
        return self._get("show_indicator")

    @property
    def cloze_notetype(self) -> str:
        return self._get("cloze_notetype")

    @property
    def debug_menu(self) -> bool:
        return self._get("debug_menu")

    @property
    def t1_extra_bold(self) -> str:
        return self._section("t1")["extra_bold"]

    @property
    def t1_back_tail(self) -> str:
        return self._section("t1")["back_tail"]

    @property
    def t2_split_long_blocks(self) -> bool:
        return self._section("t2")["split_long_blocks"]

    @property
    def t2_long_block_chars(self) -> int:
        return self._section("t2")["long_block_chars"]

    @property
    def t3_min_blocks(self) -> int:
        return self._section("t3")["min_blocks"]

    # --- tags --------------------------------------------------------------

    @property
    def tag_replaced(self) -> bool:
        return self._section("marker_tags")["tag_replaced"]

    def marker_tag(self, transition_id: str) -> str | None:
        """The tag notes touched by `transition_id` carry, or None if disabled."""
        tags = self._section("marker_tags")
        if not tags["enabled"]:
            return None
        return f"{tags['prefix']}::{transition_id}"

    # --- field roles -------------------------------------------------------

    @property
    def cloze_roles(self) -> FieldRoles:
        """Roles for `cloze_notetype`, unvalidated.

        T1 has to name the fields of a notetype the note has not been converted
        to yet, so unlike `roles_for` there are no field names to check against.
        A role naming a field that turns out not to exist is dropped when the
        note is written.
        """
        mapping = self._section("field_roles").get(self.cloze_notetype, {})
        return FieldRoles(
            text=mapping.get("text", DEFAULTS["field_roles"]["Cloze"]["text"]),
            extra=mapping.get("extra", DEFAULTS["field_roles"]["Cloze"]["extra"]),
        )

    def roles_for(self, notetype: str, field_names: list[str], is_cloze: bool) -> FieldRoles:
        """Which field plays which role for this notetype.

        A role whose field the notetype does not actually have is dropped, so a
        stale config entry cannot make a transition read a field that is not
        there. An unconfigured cloze notetype falls back to its first field for
        the text and its second for the extra, which is how Anki's own cloze
        notetypes are laid out.
        """
        configured = self._section("field_roles")
        mapping = configured.get(notetype)
        if mapping is None:
            mapping = self._cloze_fallback(field_names) if is_cloze else configured.get("*", {})

        resolved = {}
        for role in ROLES:
            name = mapping.get(role)
            resolved[role] = name if name in field_names else None
        return FieldRoles(**resolved)

    @staticmethod
    def _cloze_fallback(field_names: list[str]) -> dict[str, str]:
        mapping = {}
        if field_names:
            mapping["text"] = field_names[0]
        if len(field_names) > 1:
            mapping["extra"] = field_names[1]
        return mapping
