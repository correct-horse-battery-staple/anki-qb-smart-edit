"""Reading config.json into something the rest of the add-on can use."""

from core.config import Config

BASIC_FIELDS = ["Front", "Back"]
CLOZE_FIELDS = ["Text", "Back Extra"]


def test_defaults_apply_to_an_empty_config():
    config = Config({})

    assert config.shortcut == "Ctrl+Shift+E"
    assert config.enable_in_reviewer is True
    assert config.reviewer_after_apply == "redisplay"
    assert config.show_indicator is True
    assert config.t3_min_blocks == 3


def test_a_setting_can_be_overridden():
    assert Config({"shortcut": "Ctrl+Alt+S"}).shortcut == "Ctrl+Alt+S"


def test_roles_come_from_the_entry_for_the_notetype():
    roles = Config({}).roles_for("Cloze", CLOZE_FIELDS, is_cloze=True)

    assert roles.text == "Text"
    assert roles.extra == "Back Extra"
    assert roles.front is None


def test_an_unlisted_notetype_falls_back_to_the_wildcard_entry():
    roles = Config({}).roles_for("Basic (and reversed card)", BASIC_FIELDS, is_cloze=False)

    assert (roles.front, roles.back) == ("Front", "Back")


def test_a_role_whose_field_the_notetype_lacks_is_dropped():
    roles = Config({}).roles_for("Basic", ["Front"], is_cloze=False)

    assert roles.front == "Front"
    assert roles.back is None


def test_an_unconfigured_cloze_notetype_falls_back_to_its_first_two_fields():
    roles = Config({}).roles_for("Cloze (custom)", ["Prompt", "Source"], is_cloze=True)

    assert roles.text == "Prompt"
    assert roles.extra == "Source"


def test_an_unconfigured_cloze_notetype_with_one_field_has_no_extra():
    roles = Config({}).roles_for("Minimal cloze", ["Prompt"], is_cloze=True)

    assert roles.text == "Prompt"
    assert roles.extra is None


def test_configured_roles_win_over_the_cloze_fallback():
    config = Config({"field_roles": {"Cloze (custom)": {"text": "Source", "extra": "Prompt"}}})

    roles = config.roles_for("Cloze (custom)", ["Prompt", "Source"], is_cloze=True)

    assert roles.text == "Source"
    assert roles.extra == "Prompt"


def test_the_cloze_roles_come_from_the_entry_for_the_cloze_notetype():
    # Used by T1, which has to name the fields of a notetype the note does not
    # have yet, so there are no field names to validate against.
    roles = Config({}).cloze_roles

    assert (roles.text, roles.extra) == ("Text", "Back Extra")


def test_the_cloze_roles_follow_a_renamed_cloze_notetype():
    config = Config(
        {
            "cloze_notetype": "Cloze (mine)",
            "field_roles": {"Cloze (mine)": {"text": "Prompt", "extra": "Source"}},
        }
    )

    assert (config.cloze_roles.text, config.cloze_roles.extra) == ("Prompt", "Source")


def test_per_transition_settings_have_defaults():
    config = Config({})

    assert config.t1_extra_bold == "cloze"
    assert config.t1_back_tail == "back_extra"
    assert config.t2_split_long_blocks is False
    assert config.t2_long_block_chars == 200


def test_per_transition_settings_can_be_overridden():
    config = Config({"t1": {"extra_bold": "ignore"}, "t2": {"split_long_blocks": True}})

    assert config.t1_extra_bold == "ignore"
    assert config.t1_back_tail == "back_extra"  # untouched keys keep their default
    assert config.t2_split_long_blocks is True


def test_marker_tag_names_the_transition():
    assert Config({}).marker_tag("t3") == "smart-edit::t3"


def test_marker_tags_can_be_turned_off():
    assert Config({"marker_tags": {"enabled": False}}).marker_tag("t3") is None


def test_the_replaced_note_is_tagged_by_default():
    assert Config({}).tag_replaced is True
    assert Config({"marker_tags": {"tag_replaced": False}}).tag_replaced is False
