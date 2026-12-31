"""The XGBoost and Random Forest models must behave sensibly when a student changes ONE thing (what-if simulator).

These guard the monotonic constraints set in scripts/train_xgboost.py and scripts/train_random_forest.py. They run through the real pipeline on real
rows, because the bug they protect against (XGBoost reading the zeros of a sparse matrix as missing values) only
shows up end to end. A model is skipped when the original, unconstrained notebook export is the one in use.
"""

import numpy as np
import pandas as pd
import pytest

from app.config import EVAL_DATASET_PATH
from app.ml import FEATURES, registry


@pytest.fixture(scope="module", params=["xgboost", "random_forest"])
def pipeline(request):
    registry.load_all()
    model = registry.get(request.param)
    if not model.ready or model.path.name != f"{request.param}_model.joblib":
        pytest.skip(f"the unconstrained notebook {request.param} is in use (backend/ml/{request.param}_model.joblib is absent)")
    return model.pipeline


@pytest.fixture(scope="module")
def rows():
    return pd.read_csv(EVAL_DATASET_PATH)[FEATURES].sample(400, random_state=3)


def _risks(pipeline, rows, feature, values):
    return np.column_stack([pipeline.predict_proba(rows.assign(**{feature: v}))[:, 1] for v in values])


@pytest.mark.parametrize("feature,values", [
    ("study_hours_per_day", [0, 1, 2, 3, 4, 6]),
    ("sleep_hours", [4, 6, 7, 8, 9, 10]),
    ("lms_logins_per_week", [0, 2, 5, 8, 12]),
    ("attendance_percentage", [40, 60, 80, 100]),
    ("quiz_average", [20, 50, 80, 100]),
    ("assignment_average", [20, 50, 80, 100]),
    ("midterm_marks", [20, 50, 80, 100]),
    ("previous_cgpa", [1.5, 2.5, 3.5, 4.0]),
])
def test_more_of_a_good_thing_never_raises_the_risk(pipeline, rows, feature, values):
    steps = np.diff(_risks(pipeline, rows, feature, values), axis=1)
    assert steps.max() <= 1e-6, f"raising {feature} raised the risk for some students"


@pytest.mark.parametrize("feature,values", [
    ("social_media_hours", [0, 2, 4, 6, 8, 12]),
    ("previous_backlogs", [0, 1, 2, 3, 4]),
])
def test_more_of_a_bad_thing_never_lowers_the_risk(pipeline, rows, feature, values):
    steps = np.diff(_risks(pipeline, rows, feature, values), axis=1)
    assert steps.min() >= -1e-6, f"raising {feature} lowered the risk for some students"


def test_a_real_zero_is_not_treated_as_missing(pipeline, rows):
    """0 LMS logins / 0 social-media hours must score like a tiny value, not like a missing one."""
    for feature in ("lms_logins_per_week", "social_media_hours"):
        zero, tiny = _risks(pipeline, rows, feature, [0, 0.01]).T
        assert np.abs(zero - tiny).max() < 0.02, f"{feature}=0 is scored differently from {feature}=0.01"
