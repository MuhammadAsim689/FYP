# Back end (FastAPI, SQLAlchemy, XGBoost)

## Manual setup

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env                            # optional settings
.\.venv\Scripts\python -m alembic upgrade head    # create the tables
.\.venv\Scripts\python seed.py                    # demo data (--reset wipes and reseeds)
.\.venv\Scripts\python seed_extra.py              # more demo students (optional)
.\.venv\Scripts\python scripts\add_sample_internships.py   # sample internships (optional)
.\.venv\Scripts\python -m uvicorn app.main:app --port 5000
```

Then run `npm install` and `npm run dev` in the project root. API documentation: <http://localhost:5000/docs>.

## Settings (`.env`)

| Setting | Meaning |
|---|---|
| `DATABASE_URL` | Empty for SQLite, or a PostgreSQL URL |
| `JWT_SECRET` | Signs login tokens. When empty, a random secret is generated in `.jwt_secret` (not committed) |
| `RISK_THRESHOLD` | A probability at or above this is "At Risk" (default 0.6) |
| `PERSIST_ALERTS` | Set to `true` to keep a history of alerts |

## Models

`ml/xgboost_model.joblib` and `ml/random_forest_model.joblib` are scikit-learn pipelines with the same 21 input
columns (1 = At Risk). The administrator chooses the active model. XGBoost predictions are explained with TreeSHAP
values; Random Forest uses feature importance.

A course is evaluated at the stage supported by its data: stage 1 (profile only), stage 2 (adds attendance, quizzes and
assignments) and stage 3 (adds midterm marks). A missing assessment is never replaced by zero.

The hold-out file `ml/evaluation/test_set.csv` was reconstructed from the 5,000-row dataset with a stratified 80/20
split (`random_state=42`) because the original split was not saved. The split is by record, so the metrics can be
slightly optimistic.

The training scripts are in `scripts/` and take the path of the dataset as their argument.

## Access rules

| Role | Access |
|---|---|
| Administrator | Manages users, courses, enrolments, models and placements; reads marks |
| Teacher | Only the students enrolled in the teacher's own courses |
| Student | Only the student's own records |
