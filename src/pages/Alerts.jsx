import { useEffect, useState } from "react";

import Sidebar from "../components/Sidebar";
import Navbar from "../components/Navbar";
import RiskGauge from "../components/prediction/RiskGauge";
import { actionMeta } from "../components/prediction/actionIcons";
import { riskBand } from "../components/prediction/riskTone";

import { alertsApi } from "../services/api";
import { getUserRole } from "../utils/auth";
import { countStudents } from "../utils/stats";

import "../styles/Models.css";

const pct = (p) => `${Math.round(p * 100)}%`;

// Live alerts from the active model. Teachers: every At Risk student in their own courses.
// Students: only their own At Risk courses (nothing if they are on track everywhere).
export default function Alerts() {
    const isTeacher = getUserRole() === "teacher";
    const [data, setData] = useState(null);
    const [error, setError] = useState("");

    useEffect(() => {
        alertsApi
            .current()
            .then(setData)
            .catch((err) => setError(err.message));
    }, []);

    return (
        <div className="dashboard">
            <Sidebar />

            <div className="main-content">
                <Navbar />

                <div className="content">
                    <div className="page-header">
                        <h1>Alerts</h1>
                        <p>
                            {isTeacher
                                ? "Students in your courses who are flagged At Risk and may need early support."
                                : "Subjects where the AI sees you may need support. Acting early makes the biggest difference."}
                        </p>
                    </div>

                    {error ? (
                        <p className="loading-text">{error}</p>
                    ) : !data ? (
                        <p className="loading-text">Checking your alerts...</p>
                    ) : data.count === 0 ? (
                        <div className="alert-banner ok" role="status">
                            <span className="alert-banner-icon"><i className="bi bi-check2-circle" aria-hidden="true" /></span>
                            <div>
                                <strong>{isTeacher ? "No students are At Risk right now" : "You are on track"}</strong>
                                <p>
                                    {isTeacher
                                        ? "No students in your courses are At Risk right now."
                                        : "No alerts - you are on track in all your subjects."}
                                </p>
                            </div>
                        </div>
                    ) : (
                        <>
                            <div className="alert-banner" role="alert">
                                <span className="alert-banner-icon"><i className="bi bi-exclamation-triangle" aria-hidden="true" /></span>
                                <div>
                                    <strong>
                                        {isTeacher ? (
                                            <>{countStudents(data.alerts)} student(s) At Risk</>
                                        ) : (
                                            <>{data.count} alert{data.count === 1 ? " needs" : "s need"} your attention</>
                                        )}
                                    </strong>
                                    <p>
                                        {isTeacher
                                            ? `${data.count} course alert(s) - the cards below list what to do for each.`
                                            : "Each card shows how the AI sees the subject and the steps that help most."}
                                    </p>
                                </div>
                            </div>

                            <ul className="alert-list">
                                {data.alerts.map((a) => {
                                    const band = riskBand(a.risk_probability, data.threshold);
                                    return (
                                        <li key={`${a.studentId}-${a.courseId}`} className="alert-item">
                                            <div className="alert-item-head">
                                                <RiskGauge probability={a.risk_probability} tone={band?.tone} size={78} caption="risk" />
                                                <div className="alert-item-title">
                                                    <h3>{isTeacher ? a.studentName : a.course}</h3>
                                                    <p className="alert-item-sub">
                                                        {isTeacher
                                                            ? `${a.studentCode ?? `ID ${a.studentId}`} · ${a.courseCode} ${a.course}`
                                                            : `${a.courseCode}${a.teacher ? ` · Teacher: ${a.teacher}` : ""}`}
                                                    </p>
                                                    <span className={`risk-badge compact ${band?.tone ?? "high-risk"}`}>
                                                        {pct(a.risk_probability)} risk{band ? ` · ${band.label}` : ""}
                                                    </span>
                                                </div>
                                            </div>

                                            <p className="alert-item-message">
                                                <i className="bi bi-exclamation-circle" aria-hidden="true" /> {a.message}
                                            </p>

                                            {a.recommendations?.length > 0 && (
                                                <>
                                                    <h4 className="alert-steps-title">What helps most</h4>
                                                    <ol className="alert-steps">
                                                        {a.recommendations.slice(0, isTeacher ? 2 : 4).map((r, i) => {
                                                            const { icon, title } = actionMeta(r);
                                                            return (
                                                                <li key={i}>
                                                                    <span className="alert-step-icon" aria-hidden="true"><i className={`bi bi-${icon}`} /></span>
                                                                    <div>
                                                                        <strong>{title}</strong>
                                                                        <p>{r}</p>
                                                                    </div>
                                                                </li>
                                                            );
                                                        })}
                                                    </ol>
                                                </>
                                            )}
                                            <small className="alert-item-foot"><i className="bi bi-layers" aria-hidden="true" /> {a.stage_name}</small>
                                        </li>
                                    );
                                })}
                            </ul>
                            <p className="models-note">
                                Alerts are recalculated by the {data.model_label} model every time you open this page, so
                                they follow the latest marks and attendance.
                            </p>
                        </>
                    )}
                </div>
            </div>
        </div>
    );
}
