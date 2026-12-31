import "../../styles/Prediction.css";

export default function PredictionLoading({ message = "Analyzing student performance..." }) {
    return (
        <div className="prediction-loading" role="status" aria-live="polite">
            <div className="prediction-spinner" aria-hidden="true" />
            <h3>{message}</h3>
            <p>Loading prediction...</p>
            <div className="prediction-loading-bar" aria-hidden="true">
                <span />
            </div>
        </div>
    );
}
