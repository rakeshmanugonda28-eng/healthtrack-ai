"""Mock medical knowledge: how likely each symptom is for each condition.

These numbers are ILLUSTRATIVE, not medical facts. They exist only to generate
a synthetic dataset for a demonstration project.
"""

from dataclasses import dataclass

# Fixed order: it becomes the column order of the dataset and the model's
# feature order, so the app and the model can never disagree about it.
SYMPTOMS: tuple[str, ...] = (
    "fever",
    "cough",
    "sore_throat",
    "runny_nose",
    "sneezing",
    "headache",
    "fatigue",
    "body_ache",
    "chills",
    "nausea",
    "vomiting",
    "diarrhea",
    "abdominal_pain",
    "shortness_of_breath",
    "wheezing",
    "chest_pain",
    "loss_of_appetite",
    "burning_urination",
    "frequent_urination",
    "lower_abdominal_pain",
    "light_sensitivity",
    "itchy_eyes",
    "joint_pain",
    "skin_rash",
    "swollen_lymph_nodes",
    "dizziness",
)

# Chance that a symptom NOT listed in a profile still appears (a stray symptom).
NOISE_PROBABILITY = 0.02

# Ranges from Architecture.md section 4.1; the tests check the profiles obey them.
CORE_COUNT_RANGE = (4, 6)
CORE_PROBABILITY_RANGE = (0.6, 0.9)
OCCASIONAL_PROBABILITY_RANGE = (0.1, 0.3)


@dataclass(frozen=True)
class ConditionProfile:
    """Symptom probabilities for one condition.

    Attributes:
        core: Defining symptoms, each with a high probability.
        occasional: Symptoms that sometimes appear, each with a low probability.
    """

    core: dict[str, float]
    occasional: dict[str, float]


# Several conditions deliberately share symptoms (fever, cough, fatigue, headache)
# so the model has to weigh evidence and its confidence scores are not all 100%.
PROFILES: dict[str, ConditionProfile] = {
    "Common Cold": ConditionProfile(
        core={
            "runny_nose": 0.85,
            "sneezing": 0.75,
            "sore_throat": 0.70,
            "cough": 0.70,
            "fatigue": 0.60,
        },
        occasional={"headache": 0.20, "fever": 0.15, "body_ache": 0.15},
    ),
    "Influenza": ConditionProfile(
        core={
            "fever": 0.90,
            "body_ache": 0.85,
            "fatigue": 0.85,
            "chills": 0.75,
            "headache": 0.70,
            "cough": 0.70,
        },
        occasional={"sore_throat": 0.25, "loss_of_appetite": 0.20, "runny_nose": 0.15},
    ),
    "Allergic Rhinitis": ConditionProfile(
        core={
            "sneezing": 0.90,
            "itchy_eyes": 0.85,
            "runny_nose": 0.80,
            "fatigue": 0.60,
        },
        occasional={"headache": 0.25, "cough": 0.20, "wheezing": 0.10},
    ),
    "Migraine": ConditionProfile(
        core={
            "headache": 0.90,
            "light_sensitivity": 0.85,
            "nausea": 0.75,
            "dizziness": 0.60,
            "fatigue": 0.60,
        },
        occasional={"vomiting": 0.30, "loss_of_appetite": 0.15, "body_ache": 0.10},
    ),
    "Gastroenteritis": ConditionProfile(
        core={
            "diarrhea": 0.90,
            "nausea": 0.85,
            "vomiting": 0.80,
            "abdominal_pain": 0.80,
            "fever": 0.60,
        },
        occasional={
            "loss_of_appetite": 0.30,
            "fatigue": 0.30,
            "body_ache": 0.25,
            "chills": 0.20,
            "headache": 0.15,
        },
    ),
    "Strep Throat": ConditionProfile(
        core={
            "sore_throat": 0.90,
            "fever": 0.80,
            "swollen_lymph_nodes": 0.75,
            "headache": 0.60,
        },
        occasional={
            "fatigue": 0.30,
            "skin_rash": 0.20,
            "nausea": 0.20,
            "abdominal_pain": 0.15,
            "cough": 0.10,
        },
    ),
    "Pneumonia": ConditionProfile(
        core={
            "cough": 0.90,
            "fever": 0.85,
            "shortness_of_breath": 0.80,
            "chest_pain": 0.70,
            "fatigue": 0.70,
            "chills": 0.60,
        },
        occasional={
            "loss_of_appetite": 0.30,
            "body_ache": 0.25,
            "nausea": 0.15,
            "headache": 0.15,
        },
    ),
    "Urinary Tract Infection": ConditionProfile(
        core={
            "burning_urination": 0.90,
            "frequent_urination": 0.90,
            "lower_abdominal_pain": 0.75,
            "abdominal_pain": 0.60,
        },
        occasional={
            "fatigue": 0.30,
            "fever": 0.25,
            "nausea": 0.20,
            "chills": 0.15,
        },
    ),
    "Asthma": ConditionProfile(
        core={
            "wheezing": 0.90,
            "shortness_of_breath": 0.90,
            "cough": 0.80,
            "chest_pain": 0.60,
            "fatigue": 0.60,
        },
        occasional={"sneezing": 0.15, "runny_nose": 0.10, "dizziness": 0.10},
    ),
    "Dengue Fever": ConditionProfile(
        core={
            "fever": 0.90,
            "headache": 0.85,
            "joint_pain": 0.85,
            "body_ache": 0.80,
            "fatigue": 0.75,
            "skin_rash": 0.65,
        },
        occasional={
            "nausea": 0.30,
            "loss_of_appetite": 0.30,
            "chills": 0.25,
            "vomiting": 0.20,
            "abdominal_pain": 0.15,
            "swollen_lymph_nodes": 0.10,
        },
    ),
}

CONDITIONS: tuple[str, ...] = tuple(PROFILES)


def symptom_probabilities(condition: str) -> list[float]:
    """Return the chance of each symptom for a condition, in SYMPTOMS order.

    Listed symptoms use their profile value; every other symptom gets
    NOISE_PROBABILITY.
    """
    profile = PROFILES[condition]
    listed = {**profile.occasional, **profile.core}
    return [listed.get(symptom, NOISE_PROBABILITY) for symptom in SYMPTOMS]
