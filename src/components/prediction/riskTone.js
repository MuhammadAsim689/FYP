// CSS tone for a model status: "At Risk" | "On Track" | null (no data yet)
export function riskTone(status) {
    if (status === "At Risk") return "high-risk";
    if (status === "On Track") return "low-risk";
    return "no-risk";
}

// Text shown to people. Early-warning wording: the model flags students for support, it does not predict failure.
export const AT_RISK_LABEL = "At Risk — Early Intervention Recommended";

export function statusText(status) {
    return status === "At Risk" ? AT_RISK_LABEL : status;
}

// The model returns a probability. People read a bare "At Risk" as a verdict, so the number is shown with a band
// that is anchored to the same threshold that decides the status: At Risk always means the High or Very high band.
//   Low       below half the threshold
//   Moderate  up to the threshold
//   High      at or above the threshold
//   Very high 85% and above
const VERY_HIGH = 0.85;

export function riskBand(probability, threshold = 0.5) {
    if (probability == null) return null;
    if (probability >= VERY_HIGH) return { key: "very-high", label: "Very high", tone: "high-risk" };
    if (probability >= threshold) return { key: "high", label: "High", tone: "high-risk" };
    if (probability >= threshold / 2) return { key: "moderate", label: "Moderate", tone: "medium-risk" };
    return { key: "low", label: "Low", tone: "low-risk" };
}

// Shown wherever a risk number appears.
export const RISK_DISCLAIMER =
    "This is the model's estimate from recorded marks, attendance and background, not a prediction that you will fail. " +
    "It is meant to show where support would help, and it changes as new marks are recorded.";

// What-if results are extrapolations: the model learned from real students, not from "what if" values.
export const SIMULATION_DISCLAIMER =
    "A simulation is an estimate. Values far outside what the model has seen (for example 100% in everything) " +
    "are scored less reliably, so use the result to compare options rather than as a promise.";
