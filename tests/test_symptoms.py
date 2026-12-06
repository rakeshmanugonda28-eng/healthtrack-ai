"""Tests for symptom parsing, matching, aliases and display names."""

import pytest

from app.config import MAX_INPUT_CHARS, MAX_SYMPTOM_CHARS, MAX_SYMPTOMS
from app.messages import ERR_INPUT_TOO_LONG, ERR_NO_SYMPTOMS
from app.services.predictor import ModelBundle
from app.services.symptoms import (
    SYMPTOM_ALIASES,
    InvalidInputError,
    display_name,
    match_symptoms,
    normalize_term,
    parse_symptoms,
)
from ml.profiles import SYMPTOMS

SMALL_VOCABULARY = ["fever", "cough", "fatigue", "sore_throat"]


# --- parsing: valid input -----------------------------------------------------


def test_parse_splits_comma_separated_text() -> None:
    assert parse_symptoms("fever, cough") == ["fever", "cough"]


def test_parse_lowercases_mixed_case() -> None:
    assert parse_symptoms("FEVER, Cough, SoRe_ThRoAt") == [
        "fever",
        "cough",
        "sore_throat",
    ]


def test_parse_turns_spaces_and_hyphens_into_underscores() -> None:
    assert parse_symptoms("Sore-Throat, sore throat, SORE_THROAT") == ["sore_throat"]


def test_parse_collapses_repeated_separators() -> None:
    assert parse_symptoms("  sore  - _ throat  ") == ["sore_throat"]


def test_parse_removes_duplicates_and_keeps_first_seen_order() -> None:
    assert parse_symptoms("cough, fever, Cough, FEVER, fever") == ["cough", "fever"]


def test_parse_ignores_blank_entries_between_commas() -> None:
    assert parse_symptoms(",, fever ,  , cough,") == ["fever", "cough"]


def test_parse_merges_ticked_boxes_after_typed_text() -> None:
    assert parse_symptoms("fever", ["cough", "fever"]) == ["fever", "cough"]


def test_parse_accepts_ticked_boxes_with_no_typed_text() -> None:
    assert parse_symptoms("", ["cough"]) == ["cough"]


def test_normalize_term_strips_edge_separators() -> None:
    assert normalize_term("  -Sore Throat_ ") == "sore_throat"


# --- parsing: empty input -----------------------------------------------------


@pytest.mark.parametrize("raw_text", ["", "   ", "\t\n", ",", " , ,, ,"])
def test_parse_rejects_input_with_no_symptoms(raw_text: str) -> None:
    with pytest.raises(InvalidInputError) as info:
        parse_symptoms(raw_text)
    assert info.value.message == ERR_NO_SYMPTOMS


def test_parse_rejects_blank_ticked_boxes_when_text_is_empty() -> None:
    with pytest.raises(InvalidInputError) as info:
        parse_symptoms("  ", ["", " "])
    assert info.value.message == ERR_NO_SYMPTOMS


def test_invalid_input_error_text_is_the_user_message() -> None:
    with pytest.raises(InvalidInputError) as info:
        parse_symptoms("")
    assert str(info.value) == info.value.message == ERR_NO_SYMPTOMS


# --- parsing: limits ----------------------------------------------------------


def test_parse_accepts_exactly_the_symptom_count_limit() -> None:
    text = ", ".join(f"symptom{i}" for i in range(MAX_SYMPTOMS))
    assert len(parse_symptoms(text)) == MAX_SYMPTOMS


def test_parse_rejects_too_many_symptoms() -> None:
    text = ", ".join(f"symptom{i}" for i in range(MAX_SYMPTOMS + 1))
    with pytest.raises(InvalidInputError) as info:
        parse_symptoms(text)
    assert info.value.message == ERR_INPUT_TOO_LONG


def test_parse_does_not_count_repeats_toward_the_symptom_limit() -> None:
    assert parse_symptoms(", ".join(["fever"] * (MAX_SYMPTOMS + 10))) == ["fever"]


def test_parse_accepts_input_of_exactly_the_character_limit() -> None:
    text = "a," * (MAX_INPUT_CHARS // 2)
    assert len(text) == MAX_INPUT_CHARS
    assert parse_symptoms(text) == ["a"]


def test_parse_rejects_input_over_the_character_limit() -> None:
    with pytest.raises(InvalidInputError) as info:
        parse_symptoms("a," * (MAX_INPUT_CHARS // 2) + "a")
    assert info.value.message == ERR_INPUT_TOO_LONG


def test_parse_rejects_whitespace_padding_over_the_character_limit() -> None:
    with pytest.raises(InvalidInputError) as info:
        parse_symptoms("fever" + " " * MAX_INPUT_CHARS)
    assert info.value.message == ERR_INPUT_TOO_LONG


def test_parse_counts_ticked_box_values_toward_the_character_limit() -> None:
    tampered = ["x" * (MAX_SYMPTOM_CHARS - 10)] * 13
    assert sum(len(item) for item in tampered) > MAX_INPUT_CHARS
    with pytest.raises(InvalidInputError) as info:
        parse_symptoms("fever", tampered)
    assert info.value.message == ERR_INPUT_TOO_LONG


def test_parse_accepts_a_symptom_of_exactly_the_length_limit() -> None:
    assert parse_symptoms("a" * MAX_SYMPTOM_CHARS) == ["a" * MAX_SYMPTOM_CHARS]


def test_parse_rejects_a_symptom_over_the_length_limit() -> None:
    with pytest.raises(InvalidInputError) as info:
        parse_symptoms("a" * (MAX_SYMPTOM_CHARS + 1))
    assert info.value.message == ERR_INPUT_TOO_LONG


# --- matching -----------------------------------------------------------------


def test_match_recognizes_vocabulary_keys_directly() -> None:
    result = match_symptoms(["fever", "cough"], SMALL_VOCABULARY)
    assert result.recognized == ["fever", "cough"]
    assert result.unrecognized == []


def test_match_maps_an_alias_to_its_vocabulary_key() -> None:
    result = match_symptoms(["tired"], SMALL_VOCABULARY)
    assert result.recognized == ["fatigue"]
    assert result.unrecognized == []


def test_match_reports_unrecognized_terms() -> None:
    result = match_symptoms(["xyzzy"], SMALL_VOCABULARY)
    assert result.recognized == []
    assert result.unrecognized == ["xyzzy"]


def test_match_splits_a_mixed_list_and_keeps_order() -> None:
    result = match_symptoms(["xyzzy", "tired", "fever", "qwerty"], SMALL_VOCABULARY)
    assert result.recognized == ["fatigue", "fever"]
    assert result.unrecognized == ["xyzzy", "qwerty"]


def test_match_returns_one_result_when_alias_and_key_agree() -> None:
    result = match_symptoms(["tired", "fatigue", "exhausted"], SMALL_VOCABULARY)
    assert result.recognized == ["fatigue"]


def test_match_treats_alias_as_unrecognized_when_target_is_not_in_vocabulary() -> None:
    result = match_symptoms(["tired"], ["fever", "cough"])
    assert result.recognized == []
    assert result.unrecognized == ["tired"]


def test_match_handles_an_empty_term_list() -> None:
    result = match_symptoms([], SMALL_VOCABULARY)
    assert result.recognized == []
    assert result.unrecognized == []


def test_parse_then_match_resolves_everyday_wording() -> None:
    terms = parse_symptoms("Stomach Pain, feeling-sick, Dizzy")
    result = match_symptoms(terms, SYMPTOMS)
    assert result.recognized == ["abdominal_pain", "nausea", "dizziness"]
    assert result.unrecognized == []


# --- aliases ------------------------------------------------------------------


def test_every_alias_maps_to_a_key_in_the_model_vocabulary(
    model_bundle: ModelBundle,
) -> None:
    missing = {
        a: k for a, k in SYMPTOM_ALIASES.items() if k not in model_bundle.symptoms
    }
    assert missing == {}


def test_every_alias_maps_to_a_key_in_the_profile_vocabulary() -> None:
    assert set(SYMPTOM_ALIASES.values()) <= set(SYMPTOMS)


def test_alias_keys_are_already_in_normalized_form() -> None:
    assert [a for a in SYMPTOM_ALIASES if normalize_term(a) != a] == []


def test_alias_keys_do_not_shadow_vocabulary_keys() -> None:
    assert set(SYMPTOM_ALIASES) & set(SYMPTOMS) == set()


# --- display names ------------------------------------------------------------


def test_display_name_capitalizes_and_replaces_underscores() -> None:
    assert display_name("sore_throat") == "Sore throat"
    assert display_name("fever") == "Fever"


def test_display_name_gives_a_readable_label_for_every_vocabulary_key() -> None:
    for key in SYMPTOMS:
        label = display_name(key)
        assert label and "_" not in label and label[0].isupper()
