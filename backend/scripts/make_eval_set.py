"""Rebuild the hold-out evaluation set used by Model Evaluation.

    python scripts/make_eval_set.py "<path to AI_Student_Performance_Dataset (1).csv>"

The two shipped models were trained on a stratified 80/20 split of this 5,000-row dataset (random_state=42).
That split is not stored anywhere, so it is reconstructed here with the same parameters and written to
ml/evaluation/test_set.csv (the 21 model features + at_risk, 1 = At Risk). The script also checks the guess: a
model that was trained on the other 80% should score (almost) perfectly on those rows. If the training notebook used
different parameters, pass them (--test-size / --seed / --no-stratify) or replace test_set.csv with your own file.

Caveat: the dataset has 5 rows per student (one per course) and the split is by row, so the same student can appear
in both parts. Metrics from a row-level split are therefore somewhat optimistic.
"""

import argparse
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import EVAL_DATASET_PATH  # noqa: E402
from app.evaluation import TARGET  # noqa: E402
from app.ml import FEATURES, registry  # noqa: E402

warnings.simplefilter("ignore")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset")
    ap.add_argument("--test-size", type=float, default=0.2)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--no-stratify", action="store_true")
    ap.add_argument("--label-column", default="performance_status", help="1 = At Risk, 0 = On Track")
    args = ap.parse_args()

    df = pd.read_csv(args.dataset)
    y = df[args.label_column].astype(int)
    train_idx, test_idx = train_test_split(
        np.arange(len(df)), test_size=args.test_size, random_state=args.seed,
        stratify=None if args.no_stratify else y,
    )

    out = df.iloc[sorted(test_idx)][["student_id"] + FEATURES].copy()
    out[TARGET] = y.iloc[sorted(test_idx)].to_numpy()
    path = Path(EVAL_DATASET_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(path, index=False)

    source = Path(args.dataset).name
    description = (
        f"{len(out)} rows held out from {source} ({len(df)} rows) with train_test_split(test_size={args.test_size}, "
        f"random_state={args.seed}, stratified={not args.no_stratify}). Reconstructed: the original split is not stored. "
        "Row-level split (5 course rows per student), so metrics can be slightly optimistic."
    )
    path.with_suffix(".meta.json").write_text(json.dumps({"description": description}, indent=2), encoding="utf-8")
    print(f"wrote {len(out)} rows -> {path}")

    registry.load_all()
    print("sanity check - accuracy on the held-in rows vs the held-out rows:")
    for key in registry.available_keys():
        pipe = registry.get(key).pipeline
        acc_in = float((pipe.predict(df.iloc[train_idx][FEATURES]) == y.iloc[train_idx]).mean())
        acc_out = float((pipe.predict(out[FEATURES]) == out[TARGET]).mean())
        print(f"  {key:14s} train-part {acc_in:.4f}   held-out {acc_out:.4f}")
    print("A tree ensemble that really trained on the train-part scores ~1.0 there (Random Forest: 1.0000).")


if __name__ == "__main__":
    main()
