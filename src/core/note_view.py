"""A note as the transitions see it: fields addressed by role, not by name.

Which field plays which role is configuration (`field_roles` in config.json),
resolved by the shell before a transition ever runs. That keeps every rule in
`core/` free of assumptions about what your notetypes are called.
"""

from __future__ import annotations

from dataclasses import dataclass, field

ROLES = ("front", "back", "text", "extra")


@dataclass(frozen=True)
class FieldRoles:
    """Field name for each role this notetype has, None where it has none."""

    front: str | None = None
    back: str | None = None
    text: str | None = None
    extra: str | None = None


@dataclass
class NoteView:
    """One note: its fields, its tags, and how to address them."""

    notetype: str
    fields: dict[str, str]
    roles: FieldRoles
    tags: list[str] = field(default_factory=list)
    note_id: int | None = None
    # Whether the notetype generates cloze cards. This comes from Anki, not from
    # the field roles: the roles are configuration and can be wrong or absent,
    # while the notetype's kind is a fact. Defaults to False so a caller that
    # forgets to set it disables the cloze transitions rather than misfiring
    # them on a front/back note.
    is_cloze: bool = False

    def get(self, role: str) -> str:
        """The field playing `role`, or "" if the notetype has no such field."""
        name = getattr(self.roles, role)
        if name is None:
            return ""
        return self.fields.get(name, "")

    @property
    def front(self) -> str:
        return self.get("front")

    @property
    def back(self) -> str:
        return self.get("back")

    @property
    def text(self) -> str:
        return self.get("text")

    @property
    def extra(self) -> str:
        return self.get("extra")

    def with_fields(self, **by_role: str) -> NoteView:
        """A copy with the named roles rewritten. Other fields are carried over."""
        fields = dict(self.fields)
        for role, value in by_role.items():
            name = getattr(self.roles, role, None)
            if name is None:
                raise KeyError(f"{self.notetype!r} has no field for role {role!r}")
            fields[name] = value
        return NoteView(
            notetype=self.notetype,
            fields=fields,
            roles=self.roles,
            tags=list(self.tags),
            note_id=self.note_id,
            is_cloze=self.is_cloze,
        )
