import { useEffect, useState } from "react";

import Sidebar from "../components/Sidebar";
import Navbar from "../components/Navbar";

import { feedbackApi } from "../services/api";

import "../styles/Models.css";

const VERDICT_TEXT = {
    correct: "Correct",
    incorrect: "Incorrect",
    other: "Other observation",
};

const OUTCOME_TEXT = { at_risk: "actually at risk", on_track: "actually not at risk" };

const percent = (value) => (value == null ? "—" : `${(value * 100).toFixed(1)}%`);

const when = (iso) => new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });

export default function ModelFeedback() {
    const [summary, setSummary] = useState(null);
    const [rows, setRows] = useState([]);
    const [model, setModel] = useState("");
    const [verdict, setVerdict] = useState("");
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        feedbackApi
            .summary()
            .then(setSummary)
            .catch((err) => setError(err.message));
    }, []);

    useEffect(() => {
        const query = new URLSearchParams();
        if (model) query.set("model", model);
        if (verdict) query.set("verdict", verdict);
        const suffix = query.toString() ? `?${query}` : "";

        feedbackApi
            .list(suffix)
            .then(setRows)
            .catch((err) => setError(err.message))
            .finally(() => setLoading(false));
    }, [model, verdict]);

    return (
        <div className="dashboard">
            <Sidebar />

            <div className="main-content">
                <Navbar />

                <div className="content">
                    <div className="page-header">
                        <h1>Model Feedback</h1>
                        <p>
                            What teachers say about the predictions. This is monitoring information to judge the
                            models &mdash; it does not retrain them.
                        </p>
                    </div>

                    {error && <p className="prediction-error" role="alert">{error}</p>}

                    {summary && (
                        <>
                            <div className="metric-tiles four">
                                <div className="metric-tile"><span>Total feedback</span><strong>{summary.total}</strong></div>
                                <div className="metric-tile"><span>Prediction correct</span><strong>{summary.byVerdict.correct}</strong></div>
                                <div className="metric-tile"><span>Prediction incorrect</span><strong>{summary.byVerdict.incorrect}</strong></div>
                                <div className="metric-tile"><span>Other observations</span><strong>{summary.byVerdict.other}</strong></div>
                            </div>

                            <div className="card">
                                <h2>Feedback by model</h2>
                                <table className="models-table">
                                    <thead>
                                        <tr>
                                            <th>Model</th>
                                            <th>Feedback</th>
                                            <th>Correct</th>
                                            <th>Incorrect</th>
                                            <th>Other</th>
                                            <th>Teacher agreement</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {summary.byModel.map((m) => (
                                            <tr key={m.model}>
                                                <td><strong>{m.label}</strong></td>
                                                <td>{m.total}</td>
                                                <td>{m.correct}</td>
                                                <td>{m.incorrect}</td>
                                                <td>{m.other}</td>
                                                <td>{percent(m.agreementRate)}</td>
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                                <p className="models-note">
                                    Teacher agreement = correct &divide; (correct + incorrect). It reflects teachers&apos;
                                    opinions on the students they chose to review, so it is not the same as accuracy on a
                                    test set (see Model Evaluation).
                                </p>
                            </div>

                            <div className="card">
                                <h2>Recent teacher comments</h2>
                                {summary.recentComments.length === 0 ? (
                                    <p className="models-note">No comments yet.</p>
                                ) : (
                                    <ul className="comment-list">
                                        {summary.recentComments.map((c) => (
                                            <li key={c.id}>
                                                <p>&ldquo;{c.comment}&rdquo;</p>
                                                <small>
                                                    {c.teacher} on {c.studentName} &middot; {c.course} &middot; {c.modelLabel} &middot; {when(c.createdAt)}
                                                </small>
                                            </li>
                                        ))}
                                    </ul>
                                )}
                            </div>
                        </>
                    )}

                    <div className="card">
                        <div className="models-toolbar">
                            <h2>All feedback</h2>
                            <div className="models-filters">
                                <select value={model} onChange={(e) => setModel(e.target.value)} aria-label="Filter by model">
                                    <option value="">All models</option>
                                    <option value="xgboost">XGBoost</option>
                                    <option value="random_forest">Random Forest</option>
                                </select>
                                <select value={verdict} onChange={(e) => setVerdict(e.target.value)} aria-label="Filter by verdict">
                                    <option value="">All verdicts</option>
                                    {Object.entries(VERDICT_TEXT).map(([value, label]) => (
                                        <option key={value} value={value}>{label}</option>
                                    ))}
                                </select>
                            </div>
                        </div>

                        {loading ? (
                            <p className="loading-text">Loading feedback...</p>
                        ) : (
                            <table className="models-table">
                                <thead>
                                    <tr>
                                        <th>Date</th>
                                        <th>Teacher</th>
                                        <th>Student</th>
                                        <th>Course</th>
                                        <th>Model</th>
                                        <th>Prediction</th>
                                        <th>Teacher&apos;s view</th>
                                        <th>Comment</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    {rows.length === 0 ? (
                                        <tr><td colSpan="8" className="models-empty">No feedback found.</td></tr>
                                    ) : (
                                        rows.map((r) => (
                                            <tr key={r.id}>
                                                <td>{when(r.createdAt)}</td>
                                                <td>{r.teacher}</td>
                                                <td>{r.studentName}{r.studentCode && <><br /><small>{r.studentCode}</small></>}</td>
                                                <td>{r.course}</td>
                                                <td>{r.modelLabel ?? "—"}</td>
                                                <td>
                                                    {r.predictedStatus ?? "—"}
                                                    {r.predictedProbability != null && (
                                                        <><br /><small>{Math.round(r.predictedProbability * 100)}% risk</small></>
                                                    )}
                                                </td>
                                                <td>
                                                    <span className={`chip verdict-${r.verdict}`}>{VERDICT_TEXT[r.verdict]}</span>
                                                    {r.observedOutcome && <><br /><small>{OUTCOME_TEXT[r.observedOutcome]}</small></>}
                                                </td>
                                                <td className="models-comment">{r.comment ?? "—"}</td>
                                            </tr>
                                        ))
                                    )}
                                </tbody>
                            </table>
                        )}
                    </div>
                </div>
            </div>
        </div>
    );
}
