import { Link } from "react-router-dom";
import { Award, BrainCircuit, CalendarCheck, GraduationCap } from "lucide-react";

import { cgpaChange, predictionNote } from "./dashboardData";
import { attendanceLevel, studentLabel } from "../../utils/stats";

const initials = (name = "") => {
    const words = name.trim().split(/\s+/);
    return ((words[0]?.[0] ?? "") + (words.length > 1 ? words.at(-1)[0] : "")).toUpperCase();
};
const program = (department) => (!department ? "—" : /^BS\b/i.test(department) ? department : `BS ${department}`);

export function IdentityCard({ student }) {
    const details = [
        ["Student ID", studentLabel(student)],
        ["Email", student.email || "—"],
        ["Semester", student.semester ?? "—"],
    ];
    return (
        <section className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm">
            <div className="flex items-center gap-4">
                <span className="flex size-12 items-center justify-center rounded-full bg-[#1E293B] font-semibold text-white" aria-hidden="true">
                    {initials(student.name)}
                </span>
                <div>
                    <h2 className="text-lg font-bold text-slate-900">{student.name}</h2>
                    <p className="text-sm text-slate-500">{program(student.department)}</p>
                </div>
            </div>

            <dl className="m-0 flex flex-wrap gap-x-6 gap-y-3">
                {details.map(([label, value]) => (
                    <div key={label} className="border-0 border-l border-solid border-slate-200 pl-6">
                        <dt className="text-xs text-slate-500">{label}</dt>
                        <dd className="m-0 text-sm font-semibold break-all text-slate-900 tabular-nums">{value}</dd>
                    </div>
                ))}
            </dl>
        </section>
    );
}

function KpiCard({ icon: Icon, iconClass, label, value, valueClass = "text-slate-900", note, to, className = "border-slate-200/80 bg-white" }) {
    const classes = `flex items-start gap-4 rounded-2xl border border-solid p-5 shadow-sm ${className}`;
    const body = (
        <>
            <span className={`flex size-12 shrink-0 items-center justify-center rounded-xl ${iconClass}`}>
                <Icon className="size-5" aria-hidden="true" />
            </span>
            <span className="flex min-w-0 flex-col">
                <span className="text-[13px] text-slate-500">{label}</span>
                <span className={`sd-display text-[28px] leading-9 font-extrabold tabular-nums ${valueClass}`}>{value}</span>
                <span className="text-xs text-slate-500 tabular-nums">{note}</span>
            </span>
        </>
    );
    return to ? (
        <Link to={to} className={`${classes} no-underline transition hover:shadow-md`}>{body}</Link>
    ) : (
        <div className={classes}>{body}</div>
    );
}

function CgpaNote({ history }) {
    const change = cgpaChange(history);
    if (!change || change.delta === 0) return "Out of 4.00";
    const down = change.delta < 0;
    return (
        <>
            <span className={down ? "text-red-600" : "text-emerald-600"}>
                {down ? "▼" : "▲"} {Math.abs(change.delta)}
            </span>{" "}
            from Sem {change.since} · out of 4.00
        </>
    );
}

export function KpiGrid({ student, history, totals, prediction, predictionFailed }) {
    const { attendance, shortSubjects, subjectsWithAttendance, averageMarks, subjectsWithMarks } = totals;
    const attendanceBad = shortSubjects > 0 || attendanceLevel(attendance) === "Short";
    const status = prediction?.status;
    const tone = status === "At Risk"
        ? { card: "border-red-200 bg-red-50/70", icon: "bg-red-100 text-red-600", value: "text-red-600" }
        : status === "On Track"
            ? { card: "border-emerald-200 bg-emerald-50/70", icon: "bg-emerald-100 text-emerald-700", value: "text-emerald-700" }
            : { card: "border-slate-200/80 bg-white", icon: "bg-slate-100 text-slate-600", value: "text-slate-900" };

    return (
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard
                icon={GraduationCap}
                iconClass="bg-slate-100 text-slate-600"
                label="Previous CGPA"
                value={student.cgpa ?? "—"}
                note={<CgpaNote history={history} />}
            />
            <KpiCard
                icon={CalendarCheck}
                iconClass="bg-teal-50 text-teal-700"
                label="Attendance"
                value={attendance == null ? "—" : `${attendance}%`}
                valueClass={attendanceBad ? "text-red-600" : "text-slate-900"}
                note={subjectsWithAttendance === 0
                    ? "Not recorded yet"
                    : shortSubjects > 0
                        ? `${shortSubjects} of ${subjectsWithAttendance} subjects below 75%`
                        : "No subject below 75%"}
                to="/attendance"
            />
            <KpiCard
                icon={Award}
                iconClass="bg-amber-50 text-amber-600"
                label="Average Marks"
                value={averageMarks == null ? "—" : `${averageMarks}%`}
                note={subjectsWithMarks === 0
                    ? "Not recorded yet"
                    : `Across ${subjectsWithMarks} subject${subjectsWithMarks === 1 ? "" : "s"} (so far)`}
                to="/marks"
            />
            <KpiCard
                icon={BrainCircuit}
                iconClass={tone.icon}
                className={tone.card}
                label="AI Prediction"
                value={status ?? (predictionFailed ? "Unavailable" : prediction ? "No data" : "…")}
                valueClass={tone.value}
                note={predictionFailed ? "The prediction could not be loaded" : prediction ? predictionNote(prediction) : "Checking..."}
                to="/prediction"
            />
        </div>
    );
}
