import { TriangleAlert } from "lucide-react";

import RiskGauge from "../prediction/RiskGauge";
import { actionMeta } from "../prediction/actionIcons";
import { RISK_DISCLAIMER, riskBand } from "../prediction/riskTone";

const TONES = {
    "At Risk": { card: "border-red-200 bg-gradient-to-br from-red-50 to-white", icon: "text-red-600", pill: "bg-red-600", line: "border-red-200/80", step: "bg-red-100 text-red-600", edge: "border-l-red-400" },
    "On Track": { card: "border-emerald-200 bg-gradient-to-br from-emerald-50 to-white", icon: "text-emerald-700", pill: "bg-emerald-600", line: "border-emerald-200/80", step: "bg-emerald-100 text-emerald-700", edge: "border-l-emerald-400" },
    none: { card: "border-slate-200/80 bg-white", icon: "text-slate-500", pill: "", line: "border-slate-200", step: "bg-slate-100 text-slate-600", edge: "border-l-slate-300" },
};

const Facts = ({ items }) => (
    <ul className="m-0 flex list-none flex-col gap-2 p-0">
        {items.map((item) => (
            <li key={item} className="flex items-start gap-2.5 rounded-xl border border-solid border-slate-200/70 bg-white/80 px-3 py-2 text-xs font-medium text-slate-700 tabular-nums">
                <span className="mt-1 size-1.5 shrink-0 rounded-full bg-red-400" aria-hidden="true" />
                {item}
            </li>
        ))}
    </ul>
);

const Steps = ({ items, tone }) => (
    <ol className="m-0 flex list-none flex-col gap-2 p-0">
        {items.map((item) => {
            const { icon, title } = actionMeta(item);
            return (
                <li key={item} className={`flex items-start gap-3 rounded-xl border border-l-4 border-solid border-slate-200/70 bg-white px-3 py-2.5 shadow-xs ${tone.edge}`}>
                    <span className={`flex size-8 shrink-0 items-center justify-center rounded-lg ${tone.step}`} aria-hidden="true">
                        <i className={`bi bi-${icon}`} />
                    </span>
                    <span className="min-w-0">
                        <strong className="sd-display block text-[12.5px] font-bold text-slate-900">{title}</strong>
                        <span className="text-xs leading-snug text-slate-600">{item}</span>
                    </span>
                </li>
            );
        })}
    </ol>
);

// `course` is the highest-risk course row. Factors and actions are rules on recorded values (dashboardData.js),
// not the model's reasoning; the status and probability are the model's.
export default function RiskAnalysis({ prediction, failed, course, factors, actions }) {
    const tone = TONES[prediction?.status] ?? TONES.none;
    const band = riskBand(prediction?.risk_probability, prediction?.threshold);

    return (
        <section className={`flex min-w-0 flex-col rounded-2xl border border-solid p-5 shadow-sm lg:col-span-4 ${tone.card}`}>
            <header className="mb-3 flex items-center justify-between gap-3">
                <h2 className="flex items-center gap-2 text-[15px] font-bold text-slate-900">
                    <TriangleAlert className={`size-[18px] ${tone.icon}`} aria-hidden="true" />
                    AI Risk Analysis
                </h2>
                {tone.pill && band && (
                    <span className={`rounded-full px-3 py-0.5 text-xs font-semibold text-white ${tone.pill}`} title="Risk band">
                        {band.label}
                    </span>
                )}
            </header>

            {!prediction?.status ? (
                <p className="text-sm text-slate-500">
                    {failed ? "The prediction could not be loaded." : prediction ? "Waiting for marks and attendance." : "Checking..."}
                </p>
            ) : (
                <>
                    <div className="flex items-center gap-4">
                        <RiskGauge probability={prediction.risk_probability} tone={band?.tone} size={104} caption="risk" />
                        <div className="min-w-0">
                            <p className="text-sm font-medium text-slate-600">
                                <span className="tabular-nums">{course?.code}</span> {course?.name ?? prediction.course}
                            </p>
                            <p className="sd-display mt-0.5 text-xl font-extrabold text-slate-900 tabular-nums">
                                Estimated risk: {Math.round(prediction.risk_probability * 100)}%
                            </p>
                            <p className={`text-xs font-semibold ${prediction.status === "At Risk" ? "text-red-600" : "text-emerald-700"}`}>
                                {prediction.status === "At Risk" ? "Early intervention recommended" : "On track"}
                            </p>
                        </div>
                    </div>
                    <p className="mt-3 text-xs leading-relaxed text-slate-600">{RISK_DISCLAIMER}</p>

                    <h3 className="mt-4 mb-2 text-[13px] font-bold text-slate-900">Key risk factors</h3>
                    {factors.length ? <Facts items={factors} /> : <p className="text-xs text-slate-600">No recorded value crosses a risk limit.</p>}

                    <div className={`mt-4 border-0 border-t border-solid pt-3 ${tone.line}`}>
                        <h3 className="mb-2 text-[13px] font-bold text-slate-900">Recommended actions</h3>
                        <Steps items={actions} tone={tone} />
                    </div>
                </>
            )}
        </section>
    );
}
