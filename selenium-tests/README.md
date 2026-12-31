# Selenium UI tests

15 automated browser tests of the AI Based Student Performance Predictor (sign-in, role-based access,
navigation, model evaluation, prediction and logout). All tests are read-only: they never change the data.

## Run

1. Start the application: `start-app.bat` (or `npm run dev` in the project folder). Front end: http://localhost:5173, back end: http://localhost:5000.
2. In this folder: `python -m pip install -r requirements.txt` and then `python -m pytest -v`.
   (Chrome must be installed; Selenium downloads the matching chromedriver by itself.)

Options (environment variables): `SHOW_BROWSER=1` shows the browser window, `APP_URL` changes the address,
`ADMIN_EMAIL` / `ADMIN_PASSWORD`, `TEACHER_EMAIL` / `TEACHER_PASSWORD`, `STUDENT_EMAIL` / `STUDENT_PASSWORD` change the demo accounts.

After a run, `screenshots/` holds one browser screenshot per test and `results.json` the outcome of each test.
