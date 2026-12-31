import PredictionFeedback from "./PredictionFeedback";
import PredictionLoading from "./PredictionLoading";
import RiskPanel from "./RiskPanel";
import { PREDICTION_FIELDS } from "./predictionFields";

// `loading` shows the analysing state; `canGiveFeedback` (teachers) adds the feedback form for a stored prediction.
export default function PredictionResult({ result, history = [], loading = false, canGiveFeedback = false }) {
    if (loading) {
        return (
            <div className="prediction-card result-card">
                <h2>Prediction Result</h2>
                <PredictionLoading />
            </div>
        );
    }

    if (!result) {
        return (
            <div className="prediction-card result-card empty-result">
                <h2>Prediction Result</h2>

                <div className="empty-box">
                    <h3>No Prediction Yet</h3>
                    <p>Choose a student (or enter values) and click Generate Prediction.</p>
                </div>
            </div>
        );
    }

    const used = result.features_used;

    return (
        <div className="prediction-card result-card">
            <h2>Prediction Result</h2>

            <RiskPanel result={result} />

            {canGiveFeedback && result.prediction_id && result.scope === "course" && (
                <PredictionFeedback key={result.prediction_id} result={result} />
            )}

            {used && (
                <>
                    <h3 className="prediction-subtitle">Inputs the model used</h3>
                    <div className="prediction-details">
                        {PREDICTION_FIELDS.map((f) => (
                            <div key={f.key}>
                                <span>{f.label}</span>
                                <strong>
                                    {used[f.key] ?? <span className="not-held">not recorded</span>}
                                </strong>
                            </div>
                        ))}
                        <div>
                            <span>Overall marks (%)</span>
                            <strong>{result.total_percentage ?? "—"}</strong>
                        </div>
                    </div>
                </>
            )}

            {history.length > 0 && (
                <>
                    <h3 className="prediction-subtitle">Saved history</h3>
                    <ul className="factor-list">
                        {history.map((h) => (
                            <li key={h.id}>
                                <span>
                                    {new Date(h.createdAt).toLocaleDateString()}
                                    {h.course && <em> ({h.course})</em>}
                                </span>
                                <span className={h.status === "At Risk" ? "factor-up" : "factor-down"}>
                                    {h.status} · {Math.round(h.risk_probability * 100)}%
                                </span>
                            </li>
                        ))}
                    </ul>
                </>
            )}
        </div>
    );
}
