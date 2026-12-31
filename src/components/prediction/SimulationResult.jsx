import { riskBand, riskTone, statusText, SIMULATION_DISCLAIMER } from "./riskTone";

const pct = (p) => `${Math.round(p * 100)}%`;
const points = (delta) => `${delta > 0 ? "+" : ""}${Math.round(delta * 100)} pts`;
const fmt = (v) => (v == null ? "not recorded" : Number(Number(v).toFixed(2)));

// "4 previous backlogs", "a previous CGPA of 1.8": the fixed history the model still weighs.
function fixedFactorText(f) {
    if (f.feature === "previous_backlogs") return `${f.value} previous ${Number(f.value) === 1 ? "backlog" : "backlogs"}`;
    return `a previous CGPA of ${f.value}`;
}

const joinList = (items) => (items.length < 2 ? items.join("") : `${items.slice(0, -1).join(", ")} and ${items[items.length - 1]}`);

// Actual record against the student's new numbers: the risk, then each changed reading side by side.
export default function SimulationResult({ sim }) {
    if (!sim) return null;

    const { baseline, scenario, delta, effects } = sim;
    const fixed = sim.fixed_factors ?? [];
    const band = (snapshot) => riskBand(snapshot.risk_probability, sim.threshold);
    const moves = (e) => Math.abs(e.delta) >= 0.005;
    const showEffects = effects.some(moves); // no column at all when no single change moves the risk by itself
    const verdict =
        Math.abs(delta) < 0.005
            ? "These changes would not move your estimated risk noticeably."
            : delta < 0
              ? `These changes would lower your estimated risk by ${Math.abs(Math.round(delta * 100))} percentage points.`
              : `These changes would raise your estimated risk by ${Math.round(delta * 100)} percentage points.`;

    return (
        <div className="prediction-card simulation-card">
            <h2>Comparison &mdash; {sim.course}</h2>

            <div className="whatif-compare">
                <div>
                    <span>Actual</span>
                    <strong>{pct(baseline.risk_probability)}</strong>
                    <small className={`risk-band ${band(baseline).tone}`}>{band(baseline).label} risk band</small>
                    <em className={`risk-badge compact ${riskTone(baseline.status)}`}>{statusText(baseline.status)}</em>
                </div>
                <div className="whatif-arrow" aria-hidden="true">&rarr;</div>
                <div>
                    <span>With your new numbers</span>
                    <strong>{pct(scenario.risk_probability)}</strong>
                    <small className={`risk-band ${band(scenario).tone}`}>{band(scenario).label} risk band</small>
                    <em className={`risk-badge compact ${riskTone(scenario.status)}`}>{statusText(scenario.status)}</em>
                </div>
            </div>

            <p className={`whatif-verdict ${delta < -0.005 ? "good" : delta > 0.005 ? "bad" : ""}`}>{verdict}</p>

            {scenario.status === "At Risk" && fixed.length > 0 && (
                <p className="fixed-note">
                    <strong>Why it stays high:</strong> some things this simulator cannot change still count in the model &mdash;{" "}
                    {joinList(fixed.map(fixedFactorText))}. Improving the marks and habits you can change lowers the
                    estimate, but a history like this keeps it higher until it is cleared.
                </p>
            )}

            {baseline.stage !== scenario.stage && (
                <p className="stage-note">
                    Adding marks you do not have yet moves this subject from {baseline.stage_name} to {scenario.stage_name}.
                </p>
            )}

            <div className="whatif-table">
                <table>
                    <thead>
                        <tr>
                            <th>Reading</th>
                            <th>Actual</th>
                            <th>New</th>
                            {showEffects && <th>Effect on risk</th>}
                        </tr>
                    </thead>
                    <tbody>
                        {effects.map((e) => (
                            <tr key={e.feature}>
                                <td>{e.label}</td>
                                <td>{fmt(e.from)}</td>
                                <td><strong>{fmt(e.to)}</strong></td>
                                {showEffects && (
                                    <td className={moves(e) ? (e.delta > 0 ? "factor-up" : "factor-down") : ""}>
                                        {moves(e) ? `${e.delta < 0 ? "▼" : "▲"} ${points(e.delta)}` : "—"}
                                    </td>
                                )}
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
            <p className="model-note">
                Scored by the {sim.model_label} model.
                {showEffects && " Each row's effect changes only that value; together the effects can differ from the total because the model combines factors."}
            </p>
            <p className="risk-disclaimer">{SIMULATION_DISCLAIMER}</p>
        </div>
    );
}
