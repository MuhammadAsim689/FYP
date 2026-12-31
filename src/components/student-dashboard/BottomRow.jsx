import { Link } from "react-router-dom";
import { Bell, BookOpen, CalendarCheck, Cpu, Download, Lightbulb, Zap } from "lucide-react";

import Panel from "./Panel";
import { timeAgo } from "./dashboardData";
import { attendanceLevel } from "../../utils/stats";

const PILL = {
    Short: "bg-red-100 text-red-700",
    Warning: "bg-amber-100 text-amber-800",
    Good: "bg-emerald-100 text-emerald-700",
};
const TH = "border-0 border-b border-solid border-slate-200 bg-transparent px-1 py-2 text-left text-[11px] font-medium text-slate-500";
const TD = "border-0 border-b border-solid border-slate-100 px-1 py-2.5 align-top text-xs text-slate-700";
const none = <span className="text-slate-400">—</span>;

export function MyCourses({ rows }) {
    return (
        <Panel icon={BookOpen} title="My Courses" viewAll="/marks" className="flex-1">
            {rows.length === 0 ? (
                <p className="text-sm text-slate-500">You are not enrolled in any course yet. Ask the admin to enrol you.</p>
            ) : (
                <div className="overflow-x-auto">
                    <table className="m-0 w-full border-collapse">
                        <thead>
                            <tr>
                                {["Code", "Course", "Teacher", "Attendance", "Marks", "Risk"].map((h) => <th key={h} className={TH}>{h}</th>)}
                            </tr>
                        </thead>
                        <tbody>
                            {rows.map((row) => (
                                <tr key={row.id}>
                                    <td className={`${TD} font-semibold whitespace-nowrap text-slate-900 tabular-nums`}>{row.code}</td>
                                    <td className={TD}>{row.name}</td>
                                    <td className={TD}>{row.teacher ?? "Not assigned"}</td>
                                    <td className={`${TD} tabular-nums`}>
                                        {row.attendance == null ? none : (
                                            <span className="flex flex-wrap items-center gap-1.5">
                                                {row.attendance}%
                                                <span className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${PILL[attendanceLevel(row.attendance)]}`}>
                                                    {attendanceLevel(row.attendance)}
                                                </span>
                                            </span>
                                        )}
                                    </td>
                                    <td className={`${TD} tabular-nums`}>{row.marks == null ? none : `${Math.round(row.marks)}%`}</td>
                                    <td className={`${TD} font-bold tabular-nums ${row.riskStatus === "At Risk" ? "text-red-600" : "text-emerald-700"}`}>
                                        {row.risk == null ? none : `${Math.round(row.risk * 100)}%`}
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}
        </Panel>
    );
}

const TILE = "flex flex-col items-center justify-center gap-2 rounded-xl border-0 px-1 py-4 text-center text-[11px] font-semibold no-underline transition hover:scale-[1.02]";

export function QuickActions({ onDownload }) {
    const links = [
        { to: "/prediction", label: "View Prediction", icon: Cpu, tint: "bg-blue-50/80 text-blue-800 hover:bg-blue-100/80" },
        { to: "/attendance", label: "Check Attendance", icon: CalendarCheck, tint: "bg-emerald-50/80 text-emerald-800 hover:bg-emerald-100/80" },
        { to: "/alerts", label: "Recommendations", icon: Lightbulb, tint: "bg-purple-50/80 text-purple-800 hover:bg-purple-100/80" },
    ];
    return (
        <Panel icon={Zap} title="Quick Actions" className="lg:col-span-5">
            <div className="grid grid-cols-2 gap-3">
                {links.map(({ to, label, icon: Icon, tint }) => (
                    <Link key={label} to={to} className={`${TILE} ${tint}`}>
                        <Icon className="size-6" aria-hidden="true" />
                        <span>{label}</span>
                    </Link>
                ))}
                <button type="button" onClick={onDownload} className={`${TILE} bg-sky-50/80 text-sky-800 hover:bg-sky-100/80`}>
                    <Download className="size-6" aria-hidden="true" />
                    <span>Download Report</span>
                </button>
            </div>
        </Panel>
    );
}

export function Notifications({ items, loading, failed }) {
    return (
        <Panel icon={Bell} title="Notifications" viewAll="/alerts" className="lg:col-span-7">
            {items.length > 0 && (
                <ul className="m-0 list-none divide-y divide-solid divide-slate-100 p-0">
                    {items.map((item) => (
                        <li key={item.id} className="flex items-start gap-3 border-x-0 py-2.5">
                            <span className={`mt-1.5 size-2 shrink-0 rounded-full ${item.tone === "urgent" ? "bg-red-500" : "bg-blue-500"}`} />
                            <span className="min-w-0 flex-1 text-xs text-slate-700 tabular-nums">{item.text}</span>
                            <time className="shrink-0 text-[11px] whitespace-nowrap text-slate-400 tabular-nums">{timeAgo(item.at)}</time>
                        </li>
                    ))}
                </ul>
            )}
            {loading ? (
                <p className="text-sm text-slate-500">Loading notifications...</p>
            ) : failed ? (
                <p className="mt-2 text-xs text-slate-500">Some notifications could not be loaded.</p>
            ) : items.length === 0 && (
                <p className="text-sm text-slate-500">Nothing new right now.</p>
            )}
        </Panel>
    );
}
