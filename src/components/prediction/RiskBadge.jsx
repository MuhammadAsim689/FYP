import "../../styles/Prediction.css";
import { riskTone, statusText } from "./riskTone";

export default function RiskBadge({ status, probability, compact = false }) {
    const size = compact ? " compact" : "";

    if (!status) {
        return <span className={`risk-badge no-risk${size}`}>No data</span>;
    }

    return (
        <span className={`risk-badge ${riskTone(status)}${size}`}>
            {compact ? status : statusText(status)}
            {probability != null && ` · ${Math.round(probability * 100)}%`}
        </span>
    );
}
