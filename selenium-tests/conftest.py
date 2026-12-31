"""Shared fixtures for the Selenium UI tests of the AI Based Student Performance Predictor.

The tests drive a real Chrome browser against the running application:
    front end  http://localhost:5173   (Vite)
    back end   http://localhost:5000   (FastAPI)
Start both with `npm run dev` (or start-app.bat) before running the tests.

Every test is read-only: it signs in, navigates and reads the screen, and never changes the data.
The demo accounts can be changed with environment variables (see ACCOUNTS below).
"""
import json
import os
import re
import time
from pathlib import Path

import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

BASE_URL = os.environ.get("APP_URL", "http://localhost:5173").rstrip("/")
HERE = Path(__file__).parent
SHOTS = HERE / "screenshots"
SHOTS.mkdir(exist_ok=True)

ACCOUNTS = {
    "admin": (os.environ.get("ADMIN_EMAIL", "admin@demo.com"), os.environ.get("ADMIN_PASSWORD", "admin123")),
    "teacher": (os.environ.get("TEACHER_EMAIL", "sadia.rehman@demo.com"), os.environ.get("TEACHER_PASSWORD", "teacher123")),
    "student": (os.environ.get("STUDENT_EMAIL", "student@gmail.com"), os.environ.get("STUDENT_PASSWORD", "student123")),
}

RESULTS = []          # collected for the report
WAIT = 20             # seconds


@pytest.fixture()
def driver():
    options = webdriver.ChromeOptions()
    if os.environ.get("SHOW_BROWSER") != "1":
        options.add_argument("--headless=new")
    options.add_argument("--window-size=1440,900")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--log-level=3")
    drv = webdriver.Chrome(options=options)   # Selenium Manager finds the matching chromedriver
    drv.implicitly_wait(0)
    yield drv
    drv.quit()


def wait(drv, timeout=WAIT):
    return WebDriverWait(drv, timeout)


def open_login(drv):
    drv.get(BASE_URL + "/")
    # the button is disabled while the front end waits for the back end
    wait(drv).until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button.auth-submit")))


def sign_in(drv, role, expect_path=None):
    """Sign in through the real login form and wait for the dashboard of the role."""
    email, password = ACCOUNTS[role]
    open_login(drv)
    drv.find_element(By.CSS_SELECTOR, "input[type=email]").send_keys(email)
    drv.find_element(By.CSS_SELECTOR, "input[type=password]").send_keys(password)
    drv.find_element(By.CSS_SELECTOR, "button.auth-submit").click()
    path = expect_path or {"admin": "/admin", "teacher": "/teacher", "student": "/student"}[role]
    wait(drv).until(EC.url_to_be(BASE_URL + path))
    wait(drv).until(EC.visibility_of_element_located((By.CSS_SELECTOR, "h1")))


def page_title(drv):
    return wait(drv).until(EC.visibility_of_element_located((By.CSS_SELECTOR, "h1"))).text.strip()


def expect_title(drv, expected):
    """Wait until the page heading (h1) shows the expected text, then return it."""
    wait(drv).until(lambda d: any(h.text.strip() == expected for h in d.find_elements(By.CSS_SELECTOR, "h1")))
    return expected


def sidebar_labels(drv):
    wait(drv).until(EC.presence_of_element_located((By.CSS_SELECTOR, ".sidebar a")))
    labels = []
    for a in drv.find_elements(By.CSS_SELECTOR, ".sidebar a"):
        text = (a.get_attribute("textContent") or "").strip()
        if text:
            labels.append(re.sub(r"\d+$", "", text.split("\n")[0].strip()).strip())   # a red count badge may follow the label
    return labels


def pytest_collection_modifyitems(items):
    items.sort(key=lambda it: it.nodeid)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    if rep.when != "call":
        return
    drv = item.funcargs.get("driver")
    shot = None
    if drv is not None:
        tc_id = item.name.split("_")[1].upper()
        shot = SHOTS / f"{tc_id}.png"
        try:
            # let the page finish loading, so the screenshot shows the data and not a loading message
            WebDriverWait(drv, 10).until(lambda d: "Loading" not in d.find_element(By.TAG_NAME, "body").text)
        except Exception:
            pass
        try:
            drv.save_screenshot(str(shot))
        except Exception:
            shot = None
    doc = (item.function.__doc__ or "").strip().splitlines()
    RESULTS.append({
        "id": item.name.split("_")[1].upper().replace("TC", "TC-"),
        "name": item.name,
        "title": doc[0] if doc else item.name,
        "steps": [d.strip() for d in doc[1:] if d.strip()],
        "outcome": rep.outcome,
        "seconds": round(rep.duration, 2),
        "screenshot": shot.name if shot else None,
    })


def pytest_sessionfinish(session, exitstatus):
    (HERE / "results.json").write_text(json.dumps(
        {"finished": time.strftime("%Y-%m-%d %H:%M:%S"), "tests": RESULTS}, indent=2), encoding="utf-8")
