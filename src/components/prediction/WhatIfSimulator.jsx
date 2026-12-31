import { useEffect, useRef, useState } from "react";

import { WHAT_IF_GROUPS } from "./whatIfFields";
import { riskTone } from "./riskTone";

const toText = (v) => (v == null ? "" : String(Number(Number(v).toFixed(2))));
const pct = (p) => `${Math.round(p * 100)}%`;
const WAIT_MS = 500; // after the last keystroke, so typing "90" does not also simulate "9"

// The student's editable what-if form. Starts from the recorded values and compares on its own as soon as a
// number changes; only the changed fields are sent. Render with key={courseId} so it starts fresh per subject.
export default function WhatIfSimulator({ features, sim, busy, error, onRun, onReset }) {
    const [values, setValues] = useState({});
    const timer = useRef(null);

    useEffect(() => () => clearTimeout(timer.current), []);

    const hasLab = features?.has_lab === 1;
    const groups = WHAT_IF_GROUPS.map((g) => ({ ...g, fields: g.fields.filter((f) => !f.lab || hasLab) }));

    const current = (key) => features?.[key];
    const outOfRange = (f, text) => text !== "" && (Number(text) < f.min || Number(text) > f.max);

    // The fields of `entered` that really differ from the record and are inside their limits.
    const changesIn = (entered) => {
        const changes = {};
        for (const f of groups.flatMap((g) => g.fields)) {
            const text = f.key in entered ? entered[f.key] : "";
            if (text === "" || Number.isNaN(Number(text)) || outOfRange(f, text)) continue;
            if (current(f.key) == null || Number(text) !== Number(toText(current(f.key)))) {
                changes[f.key] = Number(text);
            }
        }
        return changes;
    };
    const changes = changesIn(values);
    const changeCount = Object.keys(changes).length;

    const update = (key, text) => {
        const next = { ...values, [key]: text };
        setValues(next);
        clearTimeout(timer.current);
        const nextChanges = changesIn(next);
        if (Object.keys(nextChanges).length === 0) onReset();
        else timer.current = setTimeout(() => onRun(nextChanges), WAIT_MS);
    };

    const reset = () => {
        clearTimeout(timer.current);
        setValues({});
        onReset();
    };

    return (
        <form onSubmit={(e) => e.preventDefault()} className="whatif-form">
            <h3>What-if simulator</h3>
            <p className="prediction-hint">
                Change any number to compare it with your actual record. The result updates on its own and nothing is
                saved. A value you have not been given yet (for example the midterm) can also be tried &mdash; the
                model then evaluates the subject at a later stage.
            </p>

            {groups.map((group) => (
                <fieldset key={group.title}>
                    <legend>{group.title}</legend>
                    <div className="prediction-form-grid">
                        {group.fields.map((f) => {
                            const text = f.key in values ? values[f.key] : toText(current(f.key));
                            const actual = current(f.key) == null ? "not recorded" : toText(current(f.key));
                            return (
                                <div key={f.key} className={f.key in changes ? "whatif-changed" : ""}>
                                    <label htmlFor={`wi-${f.key}`}>{f.label}</label>
                                    <input
                                        id={`wi-${f.key}`}
                                        type="number"
                                        min={f.min}
                                        max={f.max}
                                        step={f.step}
                                        value={text}
                                        placeholder="not recorded"
                                        onChange={(e) => update(f.key, e.target.value)}
                                    />
                                    <small className="whatif-now">
                                        Actual: {actual}
                                        {f.key in changes && <> &rarr; <strong>New: {changes[f.key]}</strong></>}
                                        {outOfRange(f, text) && (
                                            <span className="whatif-limit"> Use {f.min} to {f.max}.</span>
                                        )}
                                    </small>
                                </div>
                            );
                        })}
                    </div>
                </fieldset>
            ))}

            {/* stays at the bottom of the screen while the numbers are being edited */}
            <div className="whatif-live" role="status">
                {error ? (
                    <span className="whatif-limit">{error}</span>
                ) : changeCount === 0 ? (
                    <span>Change a number to see the comparison.</span>
                ) : sim ? (
                    <span>
                        Risk: actual <strong>{pct(sim.baseline.risk_probability)}</strong>{" "}
                        <em className={`risk-badge compact ${riskTone(sim.baseline.status)}`}>
                            {sim.baseline.status}
                        </em>{" "}
                        &rarr; new <strong>{pct(sim.scenario.risk_probability)}</strong>{" "}
                        <em className={`risk-badge compact ${riskTone(sim.scenario.status)}`}>
                            {sim.scenario.status}
                        </em>
                        {busy && " Updating..."}
                    </span>
                ) : (
                    <span>Comparing...</span>
                )}
                <button type="button" className="btn-link" onClick={reset} disabled={Object.keys(values).length === 0}>
                    Reset
                </button>
            </div>
        </form>
    );
}
