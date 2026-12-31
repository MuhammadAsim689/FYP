// Two small responsive SVG charts (no chart library needed).
import { ChartColumn, TrendingUp } from "lucide-react";

import Panel from "./Panel";
import { CGPA_TARGET } from "./dashboardData";
import { PASS_MARK } from "../../utils/stats";

const W = 340;
const H = 220;
const LEFT = 30;
const BOTTOM = 26;
const TOP = 18;
const BAR_COLORS = ["#3b82f6", "#10b981", "#8b5cf6", "#f59e0b", "#0ea5e9", "#ec4899"];

const yFor = (value, max) => TOP + (H - TOP - BOTTOM) * (1 - value / max);

function Grid({ ticks, max, right, format = String }) {
    return ticks.map((tick) => (
        <g key={tick}>
            <line x1={LEFT} x2={W - right} y1={yFor(tick, max)} y2={yFor(tick, max)} stroke="#e2e8f0" />
            <text x={LEFT - 6} y={yFor(tick, max) + 3} textAnchor="end" className="fill-slate-400 text-[10px] tabular-nums">
                {format(tick)}
            </text>
        </g>
    ));
}

const Empty = ({ children }) => (
    <p className="flex flex-1 items-center justify-center py-10 text-center text-sm text-slate-500">{children}</p>
);

export function MarksChart({ rows }) {
    const right = 52; // room for the "Pass 50%" label beside the line
    const slot = (W - LEFT - right) / Math.max(rows.length, 1);
    const width = Math.min(34, slot * 0.6);
    const passY = yFor(PASS_MARK, 100);

    return (
        <Panel icon={ChartColumn} title="Subject-wise Marks (so far)">
            {rows.every((r) => r.marks == null) ? (
                <Empty>No marks recorded yet.</Empty>
            ) : (
                <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="img"
                    aria-label={rows.map((r) => `${r.code}: ${r.marks == null ? "no marks" : `${Math.round(r.marks)}%`}`).join(", ")}>
                    <Grid ticks={[0, 25, 50, 75, 100]} max={100} right={right} />
                    {rows.map((row, i) => {
                        const x = LEFT + slot * i + (slot - width) / 2;
                        const y = yFor(row.marks ?? 0, 100);
                        return (
                            <g key={row.id}>
                                {row.marks != null && (
                                    <rect x={x} y={y} width={width} height={yFor(0, 100) - y} rx="4" fill={BAR_COLORS[i % BAR_COLORS.length]} />
                                )}
                                <text x={x + width / 2} y={y - 5} textAnchor="middle" className="fill-slate-800 text-[11px] font-semibold tabular-nums">
                                    {row.marks == null ? "—" : `${Math.round(row.marks)}%`}
                                </text>
                                <text x={x + width / 2} y={H - 9} textAnchor="middle" className={`fill-slate-500 ${rows.length > 4 ? "text-[8px]" : "text-[10px]"}`}>
                                    {row.code}
                                </text>
                            </g>
                        );
                    })}
                    <line x1={LEFT} x2={W - right} y1={passY} y2={passY} stroke="#dc2626" strokeDasharray="5 4" />
                    <text x={W - right + 4} y={passY + 3} className="fill-red-600 text-[10px] font-semibold tabular-nums">
                        Pass {PASS_MARK}%
                    </text>
                </svg>
            )}
        </Panel>
    );
}

export function CgpaChart({ history }) {
    const right = 16;
    const last = history.at(-1)?.semester ?? 1;
    const semesters = Array.from({ length: last }, (_, i) => i + 1);
    const slot = (W - LEFT - right) / last;
    const xFor = (semester) => LEFT + slot * (semester - 0.5);
    const targetY = yFor(CGPA_TARGET, 4);

    const legend = (
        <span className="flex items-center gap-1.5 text-xs whitespace-nowrap text-slate-500 tabular-nums">
            <span className="w-4 border-0 border-t-2 border-dashed border-amber-500" /> Target {CGPA_TARGET}
        </span>
    );

    return (
        <Panel icon={TrendingUp} title="CGPA Trend" aside={legend}>
            {history.length === 0 ? (
                <Empty>No completed semester CGPA recorded yet.</Empty>
            ) : (
                <>
                    <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="img"
                        aria-label={history.map((p) => `Semester ${p.semester}: ${p.cgpa}`).join(", ")}>
                        <Grid ticks={[0, 1, 2, 3, 4]} max={4} right={right} format={(t) => t.toFixed(1)} />
                        <line x1={LEFT} x2={W - right} y1={targetY} y2={targetY} stroke="#f59e0b" strokeDasharray="5 4" strokeWidth="1.5" />
                        {semesters.map((s) => (
                            <text key={s} x={xFor(s)} y={H - 9} textAnchor="middle" className="fill-slate-500 text-[10px] tabular-nums">
                                Sem {s}
                            </text>
                        ))}
                        <polyline fill="none" stroke="#1d4ed8" strokeWidth="2.5" strokeLinejoin="round"
                            points={history.map((p) => `${xFor(p.semester)},${yFor(p.cgpa, 4)}`).join(" ")} />
                        {history.map((p) => (
                            <g key={p.semester}>
                                <circle cx={xFor(p.semester)} cy={yFor(p.cgpa, 4)} r="4" fill="#fff" stroke="#1d4ed8" strokeWidth="2.5" />
                                <text x={xFor(p.semester)} y={yFor(p.cgpa, 4) - 9} textAnchor="middle" className="fill-slate-800 text-[11px] font-semibold tabular-nums">
                                    {p.cgpa}
                                </text>
                            </g>
                        ))}
                    </svg>
                    {history.length === 1 && (
                        <p className="mt-2 text-xs text-slate-500">
                            Only your previous CGPA is on record, so there is no trend to draw yet.
                        </p>
                    )}
                </>
            )}
        </Panel>
    );
}
