import { useEffect, useState } from "react";

import PredictionFeedback from "../prediction/PredictionFeedback";
import PredictionLoading from "../prediction/PredictionLoading";
import RiskPanel from "../prediction/RiskPanel";

import { predictApi } from "../../services/api";
import { withMinimumDelay } from "../../utils/delay";

// Teacher "At-Risk Inspector": the full model result for one student, scoped to the
// teacher's own courses by the server, with factor-specific action items.
export default function StudentInspector({ student, onClose }) {
    const [result, setResult] = useState(null);
    const [error, setError] = useState("");

    useEffect(() => {
        let cancelled = false;
        // Looking writes nothing. The prediction is stored only if the teacher gives feedback on it.
        withMinimumDelay(predictApi.run({ studentId: student.id }))
            .then((r) => !cancelled && setResult(r))
            .catch((err) => !cancelled && setError(err.message));
        return () => {
            cancelled = true;
        };
    }, [student.id]);

    useEffect(() => {
        const onKey = (e) => e.key === "Escape" && onClose();
        window.addEventListener("keydown", onKey);
        return () => window.removeEventListener("keydown", onKey);
    }, [onClose]);

    return (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="inspector-title"
            onClick={(e) => e.target === e.currentTarget && onClose()}>
            <div className="modal-card">
                <button className="modal-close" onClick={onClose} aria-label="Close">✕</button>
                <h2 id="inspector-title">{student.name}</h2>
                <p className="modal-sub">
                    {student.studentCode ?? `ID ${student.id}`} · {student.department ?? "—"}
                    {student.semester ? ` · Semester ${student.semester}` : ""}
                    {student.attendance != null ? ` · Attendance ${student.attendance}%` : ""}
                </p>

                {error ? (
                    <p className="prediction-error" role="alert">{error}</p>
                ) : !result ? (
                    <PredictionLoading />
                ) : (
                    <>
                        <RiskPanel result={result} />
                        {result.status && result.course_id && (
                            <PredictionFeedback key={result.course_id} result={result} />
                        )}
                    </>
                )}
            </div>
        </div>
    );
}
