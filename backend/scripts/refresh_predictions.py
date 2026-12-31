"""Re-score every student with the ACTIVE model and replace the stored prediction history with the fresh results.

    python scripts/refresh_predictions.py --dry-run     # show what would change, write nothing
    python scripts/refresh_predictions.py               # back up the database, then replace

Run it after the model file changes (for example after scripts/train_xgboost.py), so the stored history and the
Model Evaluation page come from the same model that the live pages use. Live pages (dashboards, the Prediction
page, what-if) always score with the current model and need nothing.

What it does, in one transaction:
  1. copies the database to <db>.bak-before-model-refresh-<timestamp> (SQLite only);
  2. deletes every stored prediction and stores one fresh record per (student, enrolled course) that has data;
  3. re-runs the evaluation of every available model on ml/evaluation/test_set.csv.
It refuses to run when teachers have already given feedback on stored predictions, because that feedback points at
the rows being replaced.
"""

import argparse
import shutil
import sys
from datetime import datetime
from pathlib import Path

from sqlalchemy import func, select

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import evaluation, model_service, risk  # noqa: E402
from app.database import SessionLocal, engine  # noqa: E402
from app.ml import registry  # noqa: E402
from app.models import Prediction, PredictionFeedback  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="score and report only; change nothing")
    args = ap.parse_args()

    registry.load_all()
    with SessionLocal() as db:
        model = model_service.active_model(db)
        old = db.scalars(select(Prediction)).all()
        feedback = db.scalar(select(func.count()).select_from(PredictionFeedback)) or 0
        print(f"active model: {model.label} ({model.path})")
        print(f"stored predictions now: {len(old)} ({len({(p.student_id, p.course_id) for p in old})} student/course pairs), "
              f"teacher feedback rows: {feedback}")
        if feedback:
            sys.exit("Stopping: teacher feedback points at the stored predictions and would be deleted. "
                     "Nothing was changed.")

        triples = risk.collect_rows(db)
        scored = model.explain_many([row for _, _, row in triples])
        fresh = [risk.new_prediction(sid, cid, risk.make_result(row, prob, factors, method, model.key))
                 for (sid, cid, row), (prob, factors, method) in zip(triples, scored)]
        students = len({p.student_id for p in fresh})
        at_risk = sum(p.risk_status == "At Risk" for p in fresh)
        print(f"fresh predictions: {len(fresh)} for {students} students ({at_risk} At Risk, {len(fresh) - at_risk} On Track)")

        if args.dry_run:
            print("dry run: nothing written.")
            return

        url = engine.url
        if url.get_backend_name() == "sqlite" and url.database:
            backup = Path(url.database).with_name(
                f"{Path(url.database).name}.bak-before-model-refresh-{datetime.now():%Y%m%d-%H%M%S}")
            shutil.copy2(url.database, backup)
            print("database backed up to", backup)

        for p in old:
            db.delete(p)
        db.flush()
        db.add_all(fresh)
        db.commit()
        print(f"replaced {len(old)} stored predictions with {len(fresh)} fresh ones.")

        for key in registry.available_keys():
            try:
                run = evaluation.run_evaluation(db, registry.get(key), None)
                print(f"evaluation of {registry.get(key).label} refreshed: accuracy {run.accuracy:.3f}, "
                      f"F1 {run.f1:.3f} on {run.n_samples} rows.")
            except evaluation.EvaluationUnavailable as exc:
                print("evaluation not refreshed:", exc)
                break


if __name__ == "__main__":
    main()
