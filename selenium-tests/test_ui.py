"""15 automated Selenium UI tests of the AI Based Student Performance Predictor.

Run:   python -m pytest -v
All tests are read-only (sign-in, navigation and reading the screen).
"""
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC

from conftest import (ACCOUNTS, BASE_URL, expect_title, open_login, sidebar_labels, sign_in, wait)


def text_of(drv, css):
    return wait(drv).until(EC.visibility_of_element_located((By.CSS_SELECTOR, css))).text


def test_tc01_login_page_loads(driver):
    """Login page shows the sign-in form
    Open the application address
    Check the heading, e-mail field, password field, Forgot password link and Sign in button"""
    open_login(driver)
    assert text_of(driver, ".auth-card-head h2") == "Welcome back"
    assert driver.find_element(By.CSS_SELECTOR, "input[type=email]").is_displayed()
    assert driver.find_element(By.CSS_SELECTOR, "input[type=password]").is_displayed()
    assert driver.find_element(By.LINK_TEXT, "Forgot password?").is_displayed()
    assert driver.find_element(By.CSS_SELECTOR, "button.auth-submit").text == "Sign in"


def test_tc02_admin_login_opens_admin_dashboard(driver):
    """Administrator signs in and the admin dashboard opens
    Enter the administrator e-mail and password and click Sign in
    Check the address /admin, the heading Analytics Dashboard and the saved token"""
    sign_in(driver, "admin")
    expect_title(driver, "Analytics Dashboard")
    assert driver.execute_script("return localStorage.getItem('authToken')")
    assert "Administrator" in driver.find_element(By.CSS_SELECTOR, ".navbar").text


def test_tc03_teacher_login_opens_teacher_dashboard(driver):
    """Teacher signs in and the teacher dashboard opens
    Enter the teacher e-mail and password and click Sign in
    Check the address /teacher and the heading Teacher Dashboard"""
    sign_in(driver, "teacher")
    expect_title(driver, "Teacher Dashboard")
    assert "Teacher" in driver.find_element(By.CSS_SELECTOR, ".navbar").text


def test_tc04_student_login_opens_student_dashboard(driver):
    """Student signs in and the student dashboard opens
    Enter the student e-mail and password and click Sign in
    Check the address /student, the heading Student Dashboard and the Student Portal menu"""
    sign_in(driver, "student")
    expect_title(driver, "Student Dashboard")
    assert "Student Portal" in driver.find_element(By.TAG_NAME, "body").text
    assert ACCOUNTS["student"][0] in driver.find_element(By.TAG_NAME, "body").text


def test_tc05_wrong_password_is_rejected(driver):
    """A wrong password is refused with a clear message
    Enter the administrator e-mail and a wrong password and click Sign in
    Check the error message and that the user stays on the login page"""
    open_login(driver)
    driver.find_element(By.CSS_SELECTOR, "input[type=email]").send_keys(ACCOUNTS["admin"][0])
    driver.find_element(By.CSS_SELECTOR, "input[type=password]").send_keys("wrong-password")
    driver.find_element(By.CSS_SELECTOR, "button.auth-submit").click()
    assert text_of(driver, ".auth-alert.error") == "Invalid email or password."
    assert driver.current_url == BASE_URL + "/"
    assert driver.execute_script("return localStorage.getItem('authToken')") is None


def test_tc06_empty_form_shows_validation_message(driver):
    """Empty e-mail and password are not submitted
    Leave both fields empty and click Sign in
    Check the validation message"""
    open_login(driver)
    driver.find_element(By.CSS_SELECTOR, "button.auth-submit").click()
    assert text_of(driver, ".auth-alert.error") == "Please enter both email and password."
    assert driver.current_url == BASE_URL + "/"


def test_tc07_protected_page_needs_login(driver):
    """A protected page cannot be opened without signing in
    Open /admin directly without a session
    Check that the browser is sent back to the login page"""
    driver.get(BASE_URL + "/admin")
    wait(driver).until(EC.url_to_be(BASE_URL + "/"))
    assert text_of(driver, ".auth-card-head h2") == "Welcome back"


def test_tc08_student_cannot_open_admin_page(driver):
    """Role-based access: a student cannot open the administrator dashboard
    Sign in as a student, then open /admin in the address bar
    Check that the student is returned to the student dashboard"""
    sign_in(driver, "student")
    driver.get(BASE_URL + "/admin")
    wait(driver).until(EC.url_to_be(BASE_URL + "/student"))
    expect_title(driver, "Student Dashboard")


def test_tc09_teacher_cannot_open_teacher_management(driver):
    """Role-based access: a teacher cannot open the Teachers page of the administrator
    Sign in as a teacher, then open /teachers in the address bar
    Check that the teacher is returned to the teacher dashboard"""
    sign_in(driver, "teacher")
    driver.get(BASE_URL + "/teachers")
    wait(driver).until(EC.url_to_be(BASE_URL + "/teacher"))
    expect_title(driver, "Teacher Dashboard")


def test_tc10_menu_depends_on_role(driver):
    """The navigation menu shows only the pages of the role
    Sign in as administrator and read the menu, then sign in as teacher and read the menu
    Check that Model Evaluation and Teachers are in the administrator menu only"""
    sign_in(driver, "admin")
    admin_menu = sidebar_labels(driver)
    assert {"Model Evaluation", "Teachers", "Placements", "Settings"} <= set(admin_menu)
    driver.execute_script("localStorage.clear()")
    sign_in(driver, "teacher")
    teacher_menu = sidebar_labels(driver)
    assert "Alerts" in teacher_menu and "AI Prediction" in teacher_menu
    assert "Model Evaluation" not in teacher_menu and "Teachers" not in teacher_menu


def test_tc11_admin_sees_student_list(driver):
    """Administrator opens the student list
    Sign in as administrator and click Students in the menu
    Check the heading Student Management and that the table lists students"""
    sign_in(driver, "admin")
    driver.find_element(By.LINK_TEXT, "Students").click()
    wait(driver).until(EC.url_to_be(BASE_URL + "/students"))
    expect_title(driver, "Student Management")
    wait(driver).until(lambda d: len(d.find_elements(By.CSS_SELECTOR, "table tbody tr")) >= 5)
    assert "STUDENT ID" in driver.find_element(By.CSS_SELECTOR, "table thead").text.upper()


def test_tc12_admin_sees_active_model_and_metrics(driver):
    """Administrator opens Model Evaluation and sees the active model with its metrics
    Sign in as administrator and click Model Evaluation in the menu
    Check the heading, the active model XGBoost and the accuracy, precision, recall and F1-score tiles"""
    sign_in(driver, "admin")
    driver.find_element(By.LINK_TEXT, "Model Evaluation").click()
    wait(driver).until(EC.url_to_be(BASE_URL + "/admin/models"))
    expect_title(driver, "Model Evaluation & Selection")
    wait(driver).until(lambda d: "XGBoost" in d.find_element(By.CSS_SELECTOR, ".main-content").text)
    body = driver.find_element(By.CSS_SELECTOR, ".main-content").text.upper()
    for metric in ("ACCURACY", "PRECISION", "RECALL", "F1-SCORE"):
        assert metric in body


def test_tc13_student_sees_own_risk_prediction(driver):
    """Student opens My Prediction and sees the own risk status
    Sign in as a student and click My Prediction in the menu
    Check the heading and that a risk status (At Risk or On Track) is shown"""
    sign_in(driver, "student")
    driver.find_element(By.LINK_TEXT, "My Prediction").click()
    wait(driver).until(EC.url_to_be(BASE_URL + "/prediction"))
    expect_title(driver, "AI Performance Prediction")
    wait(driver).until(lambda d: any(s in d.find_element(By.TAG_NAME, "body").text
                                     for s in ("At Risk", "On Track")))


def test_tc14_forgot_password_does_not_reveal_accounts(driver):
    """Password reset gives the same answer for an unknown e-mail
    Open Forgot password, enter an e-mail that is not registered and click Send reset link
    Check the neutral confirmation message"""
    open_login(driver)
    driver.find_element(By.LINK_TEXT, "Forgot password?").click()
    wait(driver).until(EC.url_to_be(BASE_URL + "/forgot-password"))
    wait(driver).until(EC.visibility_of_element_located((By.CSS_SELECTOR, "input[type=email]"))).send_keys(
        "nobody.registered@example.com")
    driver.find_element(By.CSS_SELECTOR, "button.auth-submit").click()
    msg = text_of(driver, ".auth-alert.success")
    assert msg.lower().startswith("if an account exists")


def test_tc15_logout_ends_the_session(driver):
    """Logout ends the session and protects the pages again
    Sign in as administrator, click Logout, then open /admin again
    Check that the token is removed and the login page is shown"""
    sign_in(driver, "admin")
    driver.find_element(By.CSS_SELECTOR, "button.navbar-logout-btn").click()
    wait(driver).until(EC.url_to_be(BASE_URL + "/"))
    assert driver.execute_script("return localStorage.getItem('authToken')") is None
    driver.get(BASE_URL + "/admin")
    wait(driver).until(EC.url_to_be(BASE_URL + "/"))
