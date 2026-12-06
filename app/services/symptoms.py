"""Turn raw user input into clean symptom keys and match them to the model.

Pure Python with no Flask imports, so it is easy to unit-test.
"""

import re
from collections.abc import Collection, Sequence
from dataclasses import dataclass

from app.config import MAX_INPUT_CHARS, MAX_SYMPTOM_CHARS, MAX_SYMPTOMS
from app.messages import ERR_INPUT_TOO_LONG, ERR_NO_SYMPTOMS

# Runs of spaces, hyphens and underscores all collapse to one underscore, so
# "Sore throat", "sore-throat" and "sore_throat" become the same key.
_SEPARATORS = re.compile(r"[\s_\-]+")

# Everyday wording -> the model's symptom key. Keys must already be in
# normalised form (see normalize_term); a test checks that and that every
# target exists in the model vocabulary.
SYMPTOM_ALIASES: dict[str, str] = {
    "tired": "fatigue",
    "tiredness": "fatigue",
    "exhausted": "fatigue",
    "exhaustion": "fatigue",
    "lethargy": "fatigue",
    "high_temperature": "fever",
    "high_fever": "fever",
    "feverish": "fever",
    "temperature": "fever",
    "coughing": "cough",
    "throat_pain": "sore_throat",
    "painful_throat": "sore_throat",
    "scratchy_throat": "sore_throat",
    "stuffy_nose": "runny_nose",
    "blocked_nose": "runny_nose",
    "nasal_congestion": "runny_nose",
    "congestion": "runny_nose",
    "nose_running": "runny_nose",
    "sneeze": "sneezing",
    "head_pain": "headache",
    "head_ache": "headache",
    "headaches": "headache",
    "body_pain": "body_ache",
    "body_aches": "body_ache",
    "muscle_pain": "body_ache",
    "muscle_ache": "body_ache",
    "muscle_aches": "body_ache",
    "myalgia": "body_ache",
    "shivering": "chills",
    "shivers": "chills",
    "nauseous": "nausea",
    "queasy": "nausea",
    "feeling_sick": "nausea",
    "vomit": "vomiting",
    "throwing_up": "vomiting",
    "diarrhoea": "diarrhea",
    "loose_stools": "diarrhea",
    "loose_motions": "diarrhea",
    "stomach_pain": "abdominal_pain",
    "stomach_ache": "abdominal_pain",
    "stomach_cramps": "abdominal_pain",
    "abdominal_cramps": "abdominal_pain",
    "belly_pain": "abdominal_pain",
    "tummy_ache": "abdominal_pain",
    "breathlessness": "shortness_of_breath",
    "short_of_breath": "shortness_of_breath",
    "difficulty_breathing": "shortness_of_breath",
    "trouble_breathing": "shortness_of_breath",
    "wheeze": "wheezing",
    "chest_tightness": "chest_pain",
    "chest_discomfort": "chest_pain",
    "no_appetite": "loss_of_appetite",
    "poor_appetite": "loss_of_appetite",
    "reduced_appetite": "loss_of_appetite",
    "painful_urination": "burning_urination",
    "burning_pee": "burning_urination",
    "dysuria": "burning_urination",
    "frequent_peeing": "frequent_urination",
    "urinating_often": "frequent_urination",
    "increased_urination": "frequent_urination",
    "pelvic_pain": "lower_abdominal_pain",
    "lower_stomach_pain": "lower_abdominal_pain",
    "lower_belly_pain": "lower_abdominal_pain",
    "photophobia": "light_sensitivity",
    "sensitivity_to_light": "light_sensitivity",
    "light_sensitive": "light_sensitivity",
    "itchy_eye": "itchy_eyes",
    "eye_itching": "itchy_eyes",
    "itching_eyes": "itchy_eyes",
    "joint_ache": "joint_pain",
    "joint_aches": "joint_pain",
    "achy_joints": "joint_pain",
    "arthralgia": "joint_pain",
    "rash": "skin_rash",
    "rashes": "skin_rash",
    "skin_rashes": "skin_rash",
    "swollen_glands": "swollen_lymph_nodes",
    "swollen_neck_glands": "swollen_lymph_nodes",
    "swollen_lymph_glands": "swollen_lymph_nodes",
    "dizzy": "dizziness",
    "lightheaded": "dizziness",
    "lightheadedness": "dizziness",
}


class InvalidInputError(ValueError):
    """The user's input is empty or over the length or count limits.

    Attributes:
        message: Text that is safe to show the user (taken from messages.py).
    """

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


@dataclass(frozen=True)
class MatchResult:
    """Outcome of matching cleaned terms to the model vocabulary."""

    recognized: list[str]
    unrecognized: list[str]


def normalize_term(term: str) -> str:
    """Lowercase, trim and turn spaces/hyphens into single underscores."""
    return _SEPARATORS.sub("_", term.strip().lower()).strip("_")


def parse_symptoms(raw_text: str, selected: Sequence[str] = ()) -> list[str]:
    """Merge free text and ticked boxes into a clean, de-duplicated key list.

    Args:
        raw_text: Comma-separated symptoms typed by the user.
        selected: Values of the ticked checkboxes.

    Returns:
        Normalised symptom keys, in first-seen order, with no blanks or repeats.

    Raises:
        InvalidInputError: If nothing was entered, or a limit from config.py is
            exceeded (total characters, number of symptoms, characters each).
    """
    # Length is checked before any cleaning so oversized input is cheap to reject.
    total_chars = len(raw_text) + sum(len(item) for item in selected)
    if total_chars > MAX_INPUT_CHARS:
        raise InvalidInputError(ERR_INPUT_TOO_LONG)

    cleaned = (normalize_term(item) for item in [*raw_text.split(","), *selected])
    terms = list(dict.fromkeys(term for term in cleaned if term))

    if not terms:
        raise InvalidInputError(ERR_NO_SYMPTOMS)
    if len(terms) > MAX_SYMPTOMS or any(len(t) > MAX_SYMPTOM_CHARS for t in terms):
        raise InvalidInputError(ERR_INPUT_TOO_LONG)
    return terms


def match_symptoms(terms: Sequence[str], vocabulary: Collection[str]) -> MatchResult:
    """Split cleaned terms into those the model knows and those it does not.

    A term is recognised if it is a vocabulary key, or an alias whose target is
    a vocabulary key. Two terms that map to the same key give one result.
    """
    known = set(vocabulary)
    recognized: list[str] = []
    unrecognized: list[str] = []
    for term in terms:
        key = term if term in known else SYMPTOM_ALIASES.get(term)
        if key in known:
            recognized.append(key)
        else:
            unrecognized.append(term)
    return MatchResult(
        recognized=list(dict.fromkeys(recognized)),
        unrecognized=list(dict.fromkeys(unrecognized)),
    )


def display_name(key: str) -> str:
    """Readable label for a symptom key: 'sore_throat' -> 'Sore throat'."""
    return key.replace("_", " ").capitalize()
