"""Shared pytest fixtures."""

import pytest

from app.services.predictor import ModelBundle, load_model_bundle
from ml.train import MODEL_PATH


@pytest.fixture(scope="session")
def model_bundle() -> ModelBundle:
    """The real committed model, loaded once for the whole test session."""
    return load_model_bundle(MODEL_PATH)
