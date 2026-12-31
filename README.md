# AI Based Student Performance Predictor

A web-based early-warning system that estimates, for every student and course, the risk of poor performance while the
semester is still running, explains the factors behind each estimate and suggests what to improve.

Final Year Project, BS Computer Science, COMSATS University Islamabad, Abbottabad Campus.
Developed by Muhammad Asim Saleem under the supervision of Ms Kainat Khalid.

## Features

| Module | What it does |
|---|---|
| Authentication | Sign-in with three roles (administrator, teacher, student), password reset and change |
| Academic data | Students, teachers, courses, subjects and enrolments, with Excel import |
| Attendance and marks | Entry on screen or from Excel by the teacher of the course |
| Prediction | Risk at three stages (pre-semester, mid-quarter, post-midterm), top factors, action items, what-if simulation |
| Dashboards and alerts | Role-based dashboards, filtered reports, Excel export, at-risk alerts |
| Model management | Compare XGBoost and Random Forest, choose the active model, collect teacher feedback |
| Behavioural profile | Study, sleep and social media hours and family background |
| Placement | Internship listings with eligibility rules and applications |

## Technology

- **Front end:** React 19, Vite 8, React Router, Chart.js, Tailwind CSS
- **Back end:** Python 3.12, FastAPI, SQLAlchemy, Alembic, JWT, bcrypt
- **Machine learning:** scikit-learn, XGBoost, Random Forest, SHAP values (TreeSHAP)
- **Database:** SQLite by default, PostgreSQL supported

## Getting started (Windows)

Requirements: [Python 3.12](https://www.python.org/downloads/) and [Node.js](https://nodejs.org/) 22.12 or newer.

1. Run `setup.bat` once. It creates the Python environment, installs the packages, creates the database with
   demonstration data and installs the front end. An internet connection is needed for this step.
2. Run `start-app.bat`. The application opens at <http://localhost:5173>, and the API documentation is at
   <http://localhost:5000/docs>.

For manual setup and configuration see [backend/README.md](backend/README.md).

### Demo accounts

| Role | E-mail | Password |
|---|---|---|
| Administrator | admin@demo.com | admin123 |
| Teacher | teacher@demo.com | teacher123 |
| Student | student@gmail.com | student123 |
| New student | newstudent@gmail.com | student123 |

These accounts and all data created by the seed scripts are fictitious and for demonstration only.

## Model performance

Measured on the hold-out set of 1,000 records at the decision threshold of 0.6.

| Model | Accuracy | Precision | Recall | F1-score | AUC |
|---|---|---|---|---|---|
| XGBoost (active) | 0.861 | 0.807 | 0.755 | 0.780 | 0.942 |
| Random Forest | 0.835 | 0.800 | 0.661 | 0.724 | 0.903 |

## Testing

| Suite | Command |
|---|---|
| Back end (pytest) | `cd backend`, `.venv\Scripts\python -m pip install -r requirements-dev.txt`, `.venv\Scripts\python -m pytest tests -q` |
| Front-end logic | `npm test` |
| Browser tests (Selenium) | see [selenium-tests/README.md](selenium-tests/README.md) |

## Project structure

```
backend/          FastAPI application, database migrations, trained models and tests
  app/            API routers, business rules, access control and model wrapper
  ml/             Trained models and the hold-out evaluation set
  scripts/        Model training and data scripts
src/              React front end
tests/            Front-end logic tests
selenium-tests/   Browser tests
setup.bat         One-time installation
start-app.bat     Starts the back end and the front end
```
