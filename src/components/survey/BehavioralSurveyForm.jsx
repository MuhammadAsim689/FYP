import { useState } from "react";

import { studentsApi } from "../../services/api";
import { MAX_DAILY_HOURS } from "./surveyUtils";

const SLIDERS = [
    { key: "studyHoursPerDay", label: "Self-study per day", min: 0, max: 8 },
    { key: "sleepHours", label: "Sleep per night", min: 3, max: 12 },
    { key: "socialMediaHours", label: "Social media per day", min: 0, max: 12 },
];

const SELECTS = [
    { key: "internetAccess", label: "Internet access", options: ["Poor", "Average", "Good"] },
    { key: "familySupport", label: "Family support", options: ["Low", "Medium", "High"] },
    { key: "parentEducation", label: "Parent education", options: ["Primary", "Secondary", "Bachelor", "Master", "Higher"] },
];

export default function BehavioralSurveyForm({ initial, submitLabel = "Save", onSaved }) {
    const [answers, setAnswers] = useState(initial);
    const [error, setError] = useState("");
    const [saved, setSaved] = useState(false);
    const [busy, setBusy] = useState(false);

    const total = answers.studyHoursPerDay + answers.sleepHours + answers.socialMediaHours;
    const overBudget = total > MAX_DAILY_HOURS;

    const set = (key, value) => {
        setSaved(false);
        setAnswers((prev) => ({ ...prev, [key]: value }));
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        setError("");

        if (overBudget) {
            setError(`Study + sleep + social media add up to ${total.toFixed(1)} hours. The total cannot exceed ${MAX_DAILY_HOURS} hours a day.`);
            return;
        }

        setBusy(true);
        try {
            const { lmsLoginsPerWeek, ...rest } = answers;
            const student = await studentsApi.saveSurvey({
                ...rest,
                ...(lmsLoginsPerWeek === "" ? {} : { lmsLoginsPerWeek }),
            });
            setSaved(true);
            onSaved?.(student);
        } catch (err) {
            setError(err.message);
        } finally {
            setBusy(false);
        }
    };

    return (
        <form onSubmit={handleSubmit}>
            {SLIDERS.map((s) => (
                <div className="survey-field" key={s.key}>
                    <label htmlFor={s.key}>
                        <span>{s.label}</span>
                        <strong>{answers[s.key].toFixed(1)} hrs</strong>
                    </label>
                    <input
                        id={s.key}
                        type="range"
                        min={s.min}
                        max={s.max}
                        step="0.5"
                        value={answers[s.key]}
                        onChange={(e) => set(s.key, Number(e.target.value))}
                    />
                </div>
            ))}

            <div className={`survey-total${overBudget ? " over" : ""}`}>
                Total accounted for: <strong>{total.toFixed(1)} / {MAX_DAILY_HOURS} hrs</strong>
                {overBudget && " - too many hours for one day, please lower one of the sliders."}
            </div>

            <div className="survey-field">
                <label htmlFor="lmsLoginsPerWeek"><span>LMS logins per week</span></label>
                <input
                    id="lmsLoginsPerWeek"
                    type="number"
                    min="0"
                    max="500"
                    step="1"
                    value={answers.lmsLoginsPerWeek}
                    onChange={(e) => set("lmsLoginsPerWeek", e.target.value === "" ? "" : Number(e.target.value))}
                />
            </div>

            {SELECTS.map((s) => (
                <div className="survey-field" key={s.key}>
                    <label htmlFor={s.key}><span>{s.label}</span></label>
                    <select id={s.key} value={answers[s.key]} onChange={(e) => set(s.key, e.target.value)}>
                        {s.options.map((o) => <option key={o}>{o}</option>)}
                    </select>
                </div>
            ))}

            {error && <p className="survey-error" role="alert">{error}</p>}
            {saved && <p className="survey-ok" role="status">Saved. Your predictions will use these answers.</p>}

            <div className="survey-actions">
                <button type="submit" className="btn-primary" disabled={busy || overBudget}>
                    {busy ? "Saving..." : submitLabel}
                </button>
            </div>
        </form>
    );
}
