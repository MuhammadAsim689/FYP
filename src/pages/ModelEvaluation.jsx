import { useEffect, useState } from "react";

import Sidebar from "../components/Sidebar";
import Navbar from "../components/Navbar";

import { modelsApi } from "../services/api";

import "../styles/Models.css";

const METRICS = [
    { key: "accuracy", label: "Accuracy", hint: "Share of all students classified correctly" },
    { key: "precision", label: "Precision", hint: "Of students flagged At Risk, how many really were" },
    { key: "recall", label: "Recall", hint: "Of students who really were At Risk, how many were caught" },
    { key: "f1", label: "F1-score", hint: "Balance of precision and recall" },
];

const percent = (value) => (value == null ? "—" : `${(value * 100).toFixed(2)}%`);

function StatusChip({ model }) {
    if (!model.available) return <span className="chip chip-off">Unavailable</span>;
    return model.isActive ? (
        <span className="chip chip-active">Active</span>
    ) : (
        <span className="chip">Available</span>
    );
}

const MODEL_COLORS = { xgboost: "#0a78a6", random_forest: "#b7791f" };
const FALLBACK_COLORS = ["#0a78a6", "#b7791f", "#2f8a4c", "#7a5cc0"];
const GRID = [0, 25, 50, 75, 100];

function MetricChart({ models }) {
    const colorOf = (model, index) => MODEL_COLORS[model.key] ?? FALLBACK_COLORS[index % FALLBACK_COLORS.length];

    if (models.length === 0) {
        return <p className="models-note">Run the evaluation to compare the models.</p>;
    }

    return (
        <div className="metric-chart">
            <div className="chart-legend">
                {models.map((m, i) => (
                    <span key={m.key}>
                        <i style={{ background: colorOf(m, i) }} />
                        {m.label}
                    </span>
                ))}
            </div>

            <div className="chart-groups">
                {METRICS.map((metric) => {
                    const top = Math.max(...models.map((m) => m.metrics[metric.key]));
                    return (
                        <div className="chart-group" key={metric.key}>
                            <div className="chart-group-title" title={metric.hint}>{metric.label}</div>
                            <div className="chart-plot">
                                {GRID.map((g) => <span className="chart-grid" style={{ left: `${g}%` }} key={g} />)}
                                {models.map((m, i) => {
                                    const value = m.metrics[metric.key];
                                    return (
                                        <div className="chart-row" key={m.key}>
                                            <div
                                                className="chart-bar"
                                                role="img"
                                                aria-label={`${m.label} ${metric.label} ${percent(value)}`}
                                                style={{ width: `${Math.max(value * 100, 1)}%`, background: colorOf(m, i) }}
                                            />
                                            <span className={`chart-value${models.length > 1 && value === top ? " top" : ""}`}>
                                                {percent(value)}
                                            </span>
                                        </div>
                                    );
                                })}
                            </div>
                        </div>
                    );
                })}
                <div className="chart-axis">
                    {GRID.map((g) => <span key={g} style={{ left: `${g}%` }}>{g}%</span>)}
                </div>
            </div>
        </div>
    );
}

export default function ModelEvaluation() {
    const [data, setData] = useState(null);
    const [error, setError] = useState("");
    const [notice, setNotice] = useState("");
    const [busy, setBusy] = useState("");

    useEffect(() => {
        modelsApi
            .list()
            .then(setData)
            .catch((err) => setError(err.message));
    }, []);

    const act = async (name, work, success) => {
        if (busy) return;
        setBusy(name);
        setError("");
        setNotice("");
        try {
            setData(await work());
            setNotice(success);
        } catch (err) {
            setError(err.message);
        } finally {
            setBusy("");
        }
    };

    const activate = (model) => {
        if (!window.confirm(`Make ${model.label} the active model? All new predictions will use it.`)) return;
        act(`select-${model.key}`, () => modelsApi.select(model.key), `${model.label} is now the active model.`);
    };

    const evaluate = (key) =>
        act(`eval-${key ?? "all"}`, () => modelsApi.evaluate(key), "Evaluation finished.");

    const dataset = data?.evaluationDataset;
    const active = data?.models.find((m) => m.isActive);

    // Best value of each metric among evaluated models (to point out the leader)
    const evaluated = data?.models.filter((m) => m.metrics) ?? [];
    const best = (key) => (evaluated.length > 1 ? Math.max(...evaluated.map((m) => m.metrics[key])) : null);

    return (
        <div className="dashboard">
            <Sidebar />

            <div className="main-content">
                <Navbar />

                <div className="content">
                    <div className="page-header">
                        <h1>Model Evaluation &amp; Selection</h1>
                        <p>Compare the trained models on a held-out dataset and choose which one scores students.</p>
                    </div>

                    {error && <p className="prediction-error" role="alert">{error}</p>}
                    {notice && <p className="survey-ok" role="status">{notice}</p>}

                    {!data ? (
                        !error && <p className="loading-text">Loading models...</p>
                    ) : (
                        <>
                            <div className="card active-model-card">
                                <div className="active-model-head">
                                    <div>
                                        <p className="models-eyebrow">Active model</p>
                                        <h2>{active?.label ?? "—"}</h2>
                                        <p className="models-note">
                                            {active?.algorithm} · used for every new prediction · threshold{" "}
                                            {data.threshold} (an operational baseline, to be tuned)
                                        </p>
                                    </div>
                                    <div className="active-model-pick">
                                        <label htmlFor="active-model-select">Current model</label>
                                        <select
                                            id="active-model-select"
                                            value={data.activeModel}
                                            disabled={!!busy}
                                            onChange={(e) =>
                                                activate(data.models.find((m) => m.key === e.target.value))
                                            }
                                        >
                                            {data.models.map((m) => (
                                                <option key={m.key} value={m.key} disabled={!m.available}>
                                                    {m.label}{m.available ? "" : " (unavailable)"}
                                                </option>
                                            ))}
                                        </select>
                                    </div>
                                </div>

                                <div className="metric-tiles">
                                    {METRICS.map((m) => (
                                        <div className="metric-tile" key={m.key} title={m.hint}>
                                            <span>{m.label}</span>
                                            <strong>{percent(active?.metrics?.[m.key])}</strong>
                                        </div>
                                    ))}
                                </div>
                                {!active?.metrics && (
                                    <p className="models-note">
                                        {active?.label} has not been evaluated yet &mdash; run the evaluation below.
                                    </p>
                                )}
                            </div>

                            <div className="card">
                                <div className="models-toolbar">
                                    <h2>Model comparison</h2>
                                    <button
                                        className="btn-primary"
                                        onClick={() => evaluate()}
                                        disabled={!!busy || !dataset?.available}
                                    >
                                        {busy === "eval-all" ? "Evaluating..." : "Run evaluation on all models"}
                                    </button>
                                </div>

                                <table className="models-table">
                                    <thead>
                                        <tr>
                                            <th>Model</th>
                                            {METRICS.map((m) => <th key={m.key}>{m.label}</th>)}
                                            <th>Status</th>
                                            <th />
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {data.models.map((model) => (
                                            <tr key={model.key} className={model.isActive ? "row-active" : ""}>
                                                <td>
                                                    <strong>{model.label}</strong>
                                                    <br />
                                                    <small>{model.algorithm}</small>
                                                </td>
                                                {METRICS.map((m) => (
                                                    <td key={m.key} className={best(m.key) === model.metrics?.[m.key] ? "best" : ""}>
                                                        {percent(model.metrics?.[m.key])}
                                                    </td>
                                                ))}
                                                <td><StatusChip model={model} /></td>
                                                <td className="models-actions">
                                                    <button
                                                        className="btn-filter"
                                                        onClick={() => evaluate(model.key)}
                                                        disabled={!!busy || !model.available || !dataset?.available}
                                                    >
                                                        {busy === `eval-${model.key}` ? "Evaluating..." : "Evaluate"}
                                                    </button>
                                                    <button
                                                        className="btn-primary"
                                                        onClick={() => activate(model)}
                                                        disabled={!!busy || !model.available || model.isActive}
                                                    >
                                                        {model.isActive ? "In use" : "Use this model"}
                                                    </button>
                                                </td>
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>

                                {data.models.map((m) => m.loadError && (
                                    <p className="prediction-error" key={m.key}>{m.label}: {m.loadError}</p>
                                ))}
                                {evaluated.length > 1 && (
                                    <p className="models-note">
                                        Highlighted values are the best of the evaluated models. Precision, recall and F1 are
                                        for the positive class (At Risk).
                                    </p>
                                )}
                            </div>

                            <div className="card">
                                <h2>Metric comparison</h2>
                                <MetricChart models={evaluated} />
                            </div>

                            {!dataset.available && <p className="prediction-error" role="alert">{dataset.problem}</p>}
                        </>
                    )}
                </div>
            </div>
        </div>
    );
}
