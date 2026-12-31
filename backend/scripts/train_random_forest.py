"""Train the Random Forest risk model with the same domain (monotonic) constraints as the XGBoost model.

    python scripts/train_random_forest.py "<path to AI_Student_Performance_Dataset (1).xlsx or .csv>"

Writes backend/ml/random_forest_model.joblib, which the app loads BEFORE the notebook export in the project root;
delete it to go back to the original. Afterwards run scripts/refresh_predictions.py.

Trade-off, measured with student-grouped cross-validation: scikit-learn applies the constraints to a forest much
more rigidly than XGBoost does, so this forest scores a little below the unconstrained one (AUC about 0.91 against
0.93). The unconstrained score was partly memorisation of students (their habits repeat across 5 course rows), so
the difference is the price of a model that never says "more social media lowers the risk". XGBoost lost nothing,
which is why it stays the recommended model. class_weight="balanced" is kept from the original forest.
"""

import argparse

from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline

import _training as t

OUT = t.ML_DIR / "random_forest_model.joblib"

PARAMS = dict(n_estimators=300, min_samples_leaf=2, class_weight="balanced", random_state=42, n_jobs=-1)


def build(X) -> Pipeline:
    return Pipeline([("preprocessing", t.preprocessing()),
                     ("model", RandomForestClassifier(monotonic_cst=t.constraint_vector(X), **PARAMS))])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset")
    ap.add_argument("--label-column", default="performance_status", help="1 = At Risk, 0 = On Track")
    args = ap.parse_args()
    t.run(args.dataset, args.label_column, build, OUT, PARAMS)
