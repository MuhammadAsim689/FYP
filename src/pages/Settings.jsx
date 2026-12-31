import { useState } from "react";

import Sidebar from "../components/Sidebar";
import Navbar from "../components/Navbar";

import { authApi } from "../services/api";
import { getLoggedInUser } from "../utils/auth";

import "../styles/Settings.css";

const emptyForm = { currentPassword: "", newPassword: "", confirmPassword: "" };

export default function Settings() {
    const user = getLoggedInUser();

    const [form, setForm] = useState(emptyForm);
    const [saving, setSaving] = useState(false);
    const [message, setMessage] = useState("");
    const [error, setError] = useState("");

    const change = (name) => (e) => {
        setMessage("");
        setError("");
        setForm({ ...form, [name]: e.target.value });
    };

    const submit = async (e) => {
        e.preventDefault();
        if (form.newPassword.length < 6) {
            setError("The new password must be at least 6 characters.");
            return;
        }
        if (form.newPassword !== form.confirmPassword) {
            setError("The new password and its confirmation do not match.");
            return;
        }
        setSaving(true);
        try {
            await authApi.changePassword(form.currentPassword, form.newPassword);
            setForm(emptyForm);
            setMessage("Your password has been changed.");
        } catch (err) {
            setError(err.message);
        } finally {
            setSaving(false);
        }
    };

    return (
        <div className="dashboard">
            <Sidebar />

            <div className="main-content">
                <Navbar />

                <div className="content">
                    <div className="page-header">
                        <h1>Settings</h1>
                        <p>Your account and password.</p>
                    </div>

                    <div className="card settings-card">
                        <h2>Account</h2>
                        <dl className="settings-account">
                            <dt>Name</dt>
                            <dd>{user?.name}</dd>
                            <dt>Email</dt>
                            <dd>{user?.email}</dd>
                            <dt>Role</dt>
                            <dd className="settings-role">{user?.role}</dd>
                        </dl>
                    </div>

                    <div className="card settings-card">
                        <h2>Change password</h2>
                        <form className="settings-form" onSubmit={submit}>
                            <label htmlFor="current-password">Current password</label>
                            <input
                                id="current-password"
                                type="password"
                                autoComplete="current-password"
                                value={form.currentPassword}
                                onChange={change("currentPassword")}
                                required
                            />

                            <label htmlFor="new-password">New password</label>
                            <input
                                id="new-password"
                                type="password"
                                autoComplete="new-password"
                                value={form.newPassword}
                                onChange={change("newPassword")}
                                minLength={6}
                                maxLength={72}
                                required
                            />

                            <label htmlFor="confirm-password">Confirm new password</label>
                            <input
                                id="confirm-password"
                                type="password"
                                autoComplete="new-password"
                                value={form.confirmPassword}
                                onChange={change("confirmPassword")}
                                required
                            />

                            {message && <p className="survey-ok" role="status">{message}</p>}
                            {error && <p className="prediction-error" role="alert">{error}</p>}

                            <button type="submit" className="btn-primary" disabled={saving}>
                                {saving ? "Saving..." : "Change password"}
                            </button>
                        </form>
                    </div>
                </div>
            </div>
        </div>
    );
}
