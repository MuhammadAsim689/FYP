import RiskGauge from "./RiskGauge";
import { actionMeta } from "./actionIcons";
import { RISK_DISCLAIMER, riskBand, riskTone, statusText } from "./riskTone";

import "../../styles/Prediction.css";

const YES_NO = new Set(["has_lab"]);
const fmtValue = (v, feature) =>
    v == null ? "not recorded"
    : YES_NO.has(feature) ? (v ? "Yes" : "No")
    : typeof v === "number" ? Number(v.toFixed(2))
    : String(v);

// What the model weighed most. SHAP factors push the risk up or down; the fallback (model importance) only says
// how much a feature matters in general, so it is labelled "Influence" and never as raising or lowering risk.
function Drivers({ factors, note }) {
    const shown = factors.slice(0, 5);
    const widest = Math.max(...shown.map((f) => Math.abs(f.impact)), 0.0001);
    const words = { increases_risk: "Raises risk", reduces_risk: "Lowers risk", model_importance: "Influence" };

    return (
        <section className="risk-section">
            <h3><i className="bi bi-bar-chart-steps" aria-hidden="true" /> What drives this result</h3>
            <ul className="driver-list">
                {shown.map((f) => (
                    <li key={f.feature} className={`driver ${f.direction}`}>
                        <div className="driver-head">
                            <span className="driver-name">{f.label}</span>
                            <span className="driver-value">{fmtValue(f.value, f.feature)}</span>
                            <span className="driver-dir">{words[f.direction] ?? "Influence"}</span>
                        </div>
                        <div className="driver-track" aria-hidden="true">
                            <span style={{ width: `${Math.max(6, (Math.abs(f.impact) / widest) * 100)}%` }} />
                        </div>
                    </li>
                ))}
            </ul>
            {note && <p className="risk-footnote">{note}</p>}
        </section>
    );
}

function Actions({ items, atRisk }) {
    return (
        <section className="risk-section">
            <h3>
                <i className={`bi ${atRisk ? "bi-rocket-takeoff" : "bi-patch-check"}`} aria-hidden="true" />{" "}
                {atRisk ? "Suggested next steps" : "Status"}
            </h3>
            <ol className={`action-cards${atRisk ? "" : " ok"}`}>
                {items.map((item, i) => {
                    const { icon, title } = atRisk ? actionMeta(item.message, item.factor) : { icon: "check2-circle", title: "On track" };
                    return (
                        <li key={`${i}-${item.message}`} className="action-card" style={{ "--i": i }}>
                            <span className="action-icon" aria-hidden="true"><i className={`bi bi-${icon}`} /></span>
                            <div>
                                <strong>{title}</strong>
                                <p>{item.message}</p>
                            </div>
                        </li>
                    );
                })}
            </ol>
        </section>
    );
}

// Renders one response of POST /api/predict:
// { status, risk_probability, action_items, courses?, ... }
export default function RiskPanel({ result }) {
    if (!result) return null;

    if (!result.status) {
        return <p className="loading-text">{result.message || "No prediction available."}</p>;
    }

    const tone = riskTone(result.status);
    const panelTone = result.status === "At Risk" ? "tone-high" : "tone-low"; // own class names: .high-risk / .low-risk are filled chips
    const [headline, subline] = statusText(result.status).split(" — ");
    const band = riskBand(result.risk_probability, result.threshold);
    const items = result.action_items?.length
        ? result.action_items
        : (result.recommendations || []).map((message) => ({ message }));
    const factors = result.top_contributing_factors ?? [];
    const atRisk = result.status === "At Risk";

    return (
        <div className={`risk-panel ${panelTone}`}>
            <section className="risk-hero">
                <RiskGauge probability={result.risk_probability} tone={band?.tone ?? tone} />
                <div className="risk-hero-body">
                    <span className="eyebrow">
                        {result.course ? (result.scope === "overall" ? `Highest risk · ${result.course}` : result.course) : "Early-warning result"}
                    </span>
                    <h3 className="risk-headline">{headline}</h3>
                    {subline && <p className="risk-subline">{subline}</p>}
                    <div className="risk-chips">
                        {band && <span className={`risk-band ${band.tone}`}>{band.label} risk band</span>}
                        {result.stage_name && (
                            <span className="chip-soft"><i className="bi bi-layers" aria-hidden="true" /> {result.stage_name}</span>
                        )}
                    </div>
                </div>
            </section>

            <p className="risk-disclaimer">{RISK_DISCLAIMER}</p>

            {factors.length > 0 && <Drivers factors={factors} note={result.explanation_note} />}

            {items.length > 0 && <Actions items={items} atRisk={atRisk} />}

            {result.courses?.length > 1 && (
                <section className="risk-section">
                    <h3><i className="bi bi-collection" aria-hidden="true" /> By course</h3>
                    <ul className="course-risk-list">
                        {result.courses.map((c) => (
                            <li key={c.courseId}>
                                <div className="course-risk-head">
                                    <span>{c.course}</span>
                                    <span className={c.status === "At Risk" ? "factor-up" : "factor-down"}>
                                        {c.status} · {Math.round(c.risk_probability * 100)}%
                                    </span>
                                </div>
                                <div className="course-risk-track" aria-hidden="true">
                                    <span
                                        className={c.status === "At Risk" ? "high-risk" : "low-risk"}
                                        style={{ width: `${Math.max(3, Math.round(c.risk_probability * 100))}%` }}
                                    />
                                </div>
                            </li>
                        ))}
                    </ul>
                </section>
            )}

            {result.model_label && (
                <p className="model-note"><i className="bi bi-cpu" aria-hidden="true" /> Scored by the {result.model_label} model.</p>
            )}
        </div>
    );
}
