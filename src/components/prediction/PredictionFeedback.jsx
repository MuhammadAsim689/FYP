import { useEffect, useState } from "react";

import { feedbackApi } from "../../services/api";

const VERDICTS = [
    { value: "correct", title: "Prediction appears correct", hint: "It matches what I see in class." },
    { value: "incorrect", title: "Prediction appears incorrect", hint: "The student's real situation is different." },
    { value: "other", title: "Other observation", hint: "Something useful the model cannot know." },
];

const OUTCOME_TEXT = { at_risk: "Student was actually at risk", on_track: "Student was actually not at risk" };

// A teacher's judgement of one prediction. Render it with a key per prediction so it starts fresh for each.
// `prediction_id` is empty when this result is not stored yet; the server stores it when feedback is sent.
// It is monitoring information for the admin - it does not retrain or change the model.
export default function PredictionFeedback({ result }) {
    const predicted = result.status === "At Risk" ? "at_risk" : "on_track";
    const opposite = predicted === "at_risk" ? "on_track" : "at_risk";

    const [verdict, setVerdict] = useState("");
    const [outcome, setOutcome] = useState("");
    const [comment, setComment] = useState("");
    const [busy, setBusy] = useState(false);
    const [message, setMessage] = useState("");
    const [error, setError] = useState("");
    const [hasSaved, setHasSaved] = useState(false);

    // Show what this teacher already said about this prediction, if anything.
    useEffect(() => {
        if (!result.prediction_id) return undefined;
        let cancelled = false;
        feedbackApi
            .mine(result.prediction_id)
            .then((fb) => {
                if (cancelled || !fb) return;
                setVerdict(fb.verdict);
                setOutcome(fb.verdict === "other" ? fb.observedOutcome ?? "" : "");
                setComment(fb.comment ?? "");
                setHasSaved(true);
            })
            .catch(() => {});
        return () => {
            cancelled = true;
        };
    }, [result.prediction_id]);

    // For a plain correct / incorrect verdict the actual situation follows from the (binary) prediction.
    const actual = verdict === "correct" ? predicted : verdict === "incorrect" ? opposite : outcome;

    const submit = async (e) => {
        e.preventDefault();
        if (busy || !verdict) return;
        setBusy(true);
        setError("");
        setMessage("");
        try {
            await feedbackApi.submit({
                studentId: result.student_id,
                courseId: result.course_id,
                predictionId: result.prediction_id,
                verdict,
                observedOutcome: actual || null,
                comment: comment.trim() || null,
            });
            setHasSaved(true);
            setMessage("Thank you - your feedback was saved for model review.");
        } catch (err) {
            setError(err.message);
        } finally {
            setBusy(false);
        }
    };

    const needsComment = verdict === "other" && !comment.trim();

    return (
        <form className="feedback-box" onSubmit={submit}>
            <h3>Prediction Feedback</h3>
            <p className="feedback-sub">
                Does this result match what you see in {result.course ?? "this course"}? Your answer helps the admin
                judge how well the model performs.
            </p>

            <div className="feedback-options" role="radiogroup" aria-label="Your verdict">
                {VERDICTS.map((v) => (
                    <label key={v.value} className={`feedback-option${verdict === v.value ? " selected" : ""}`}>
                        <input
                            type="radio"
                            name="verdict"
                            value={v.value}
                            checked={verdict === v.value}
                            onChange={() => setVerdict(v.value)}
                        />
                        <span>
                            <strong>{v.title}</strong>
                            <em>{v.hint}</em>
                        </span>
                    </label>
                ))}
            </div>

            {(verdict === "correct" || verdict === "incorrect") && (
                <p className="feedback-derived">Recorded as: {OUTCOME_TEXT[actual]}.</p>
            )}

            {verdict === "other" && (
                <div className="feedback-field">
                    <label htmlFor="feedback-outcome">What is the student&apos;s actual situation? (optional)</label>
                    <select id="feedback-outcome" value={outcome} onChange={(e) => setOutcome(e.target.value)}>
                        <option value="">Not sure</option>
                        <option value="at_risk">{OUTCOME_TEXT.at_risk}</option>
                        <option value="on_track">{OUTCOME_TEXT.on_track}</option>
                    </select>
                </div>
            )}

            <div className="feedback-field">
                <label htmlFor="feedback-comment">
                    Comment {verdict === "other" ? "(required)" : "(optional)"}
                </label>
                <textarea
                    id="feedback-comment"
                    rows={3}
                    maxLength={1000}
                    value={comment}
                    onChange={(e) => setComment(e.target.value)}
                    placeholder="e.g. Attendance recovered after the warning, or: struggling with the lab component"
                />
                <span className="feedback-count">{comment.length}/1000</span>
            </div>

            {error && <p className="prediction-error" role="alert">{error}</p>}
            {message && <p className="survey-ok" role="status">{message}</p>}

            <button type="submit" className="btn-primary" disabled={busy || !verdict || needsComment}>
                {busy ? "Saving..." : hasSaved ? "Update feedback" : "Submit feedback"}
            </button>
            <p className="feedback-footnote">
                Feedback is kept for model evaluation and monitoring only. It does not retrain the model.
            </p>
        </form>
    );
}
