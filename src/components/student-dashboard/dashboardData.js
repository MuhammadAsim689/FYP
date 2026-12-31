// Pure calculations behind the Student Dashboard. Everything comes from data the API already returns.
import { LOW_ATTENDANCE, PASS_MARK, attendanceLevel, attendancePercent, average } from "../../utils/stats.js";

// The limits behind "Key risk factors" and "Recommended actions". Change them here.
// These are fixed rules on recorded values - they are not the model's reasoning and never change its prediction.
export const RISK_LIMITS = {
    attendance: LOW_ATTENDANCE, // below this %
    midterm: PASS_MARK,         // below this %
    quiz: PASS_MARK,            // below this %
    assignment: PASS_MARK,      // below this %
    cgpa: 2.0,                  // previous CGPA below this
    backlogs: 0,                // more than this many
};
export const CGPA_TARGET = 2.5;

const sum = (rows, key) => rows.reduce((total, r) => total + Number(r[key]), 0);
const round = (value) => (value == null ? null : Math.round(value));
const number = (value) => Number(Number(value).toFixed(1)); // 41.63 -> 41.6, 40.0 -> 40
const plural = (count, word) => `${count} ${word}${count === 1 ? "" : "s"}`;

/** One row per enrolled course. The charts, the table and the risk card all read these rows. */
export function courseRows(courses, attendance, marks, prediction) {
    return courses.map((course) => {
        const records = attendance.filter((r) => r.courseId === course.id);
        const mark = marks.find((m) => m.courseId === course.id);
        // POST /api/predict (no courseId) lists every scored course in `courses`
        const risk = prediction?.courses?.find((c) => c.courseId === course.id);
        return {
            id: course.id,
            code: course.code,
            name: course.name,
            teacher: course.teacherId ? course.teacher : null,
            attendance: attendancePercent(sum(records, "attendedClasses"), sum(records, "totalClasses")),
            lastClassDate: records.map((r) => r.lastClassDate).filter(Boolean).sort().at(-1) ?? null,
            marks: mark?.total ?? null,
            midterm: mark?.midtermMarks ?? null,
            quiz: mark?.quizAvg ?? null,
            assignment: mark?.assignmentAvg ?? null,
            risk: risk?.risk_probability ?? null,
            riskStatus: risk?.status ?? null,
        };
    });
}

export function summary(rows, attendance, marks) {
    const withAttendance = rows.filter((r) => r.attendance != null);
    return {
        // total attended / total classes, as before
        attendance: attendancePercent(sum(attendance, "attendedClasses"), sum(attendance, "totalClasses")),
        shortSubjects: withAttendance.filter((r) => attendanceLevel(r.attendance) === "Short").length,
        subjectsWithAttendance: withAttendance.length,
        averageMarks: round(average(marks.map((m) => m.total))),
        subjectsWithMarks: rows.filter((r) => r.marks != null).length,
    };
}

export function predictionNote(prediction) {
    const scored = prediction?.courses ?? [];
    if (!prediction?.status || scored.length === 0) return "Waiting for marks and attendance";
    const atRisk = scored.filter((c) => c.status === "At Risk").length;
    if (scored.length === 1) return atRisk ? "Your course is at risk" : "Your course is on track";
    if (atRisk === 0) return `All ${scored.length} courses on track`;
    if (atRisk === scored.length) return `All ${scored.length} courses at risk`;
    return `${atRisk} of ${scored.length} courses at risk`;
}

/**
 * CGPA per completed semester.
 * @typedef {{ semester: number, cgpa: number }} CgpaPoint
 * @returns {CgpaPoint[]}
 */
export function cgpaHistory(student) {
    // CONNECT THE BACKEND HERE: the API stores only the previous CGPA today. If GET /api/students/me later returns
    // `cgpaHistory: [{ semester, cgpa }]`, it is used as it is (chart and "change from Sem N" appear by themselves).
    if (student.cgpaHistory?.length) return [...student.cgpaHistory].sort((a, b) => a.semester - b.semester);
    // Fallback: the one real value we have, placed at the last completed semester. Nothing is invented.
    if (student.cgpa == null || !(student.semester > 1)) return [];
    return [{ semester: student.semester - 1, cgpa: student.cgpa }];
}

export function cgpaChange(history) {
    if (history.length < 2) return null;
    const [before, last] = history.slice(-2);
    return { delta: number(last.cgpa - before.cgpa), since: before.semester };
}

function weaknesses(row) {
    const low = (key) => row[key] != null && number(row[key]) < RISK_LIMITS[key];
    return { attendance: low("attendance"), midterm: low("midterm"), quiz: low("quiz"), assignment: low("assignment") };
}

/** Up to three lines: attendance, assessment marks, earlier record. Only conditions that are true. */
export function riskFactors(student, row) {
    const weak = weaknesses(row);
    const marks = [
        weak.midterm && `midterm ${number(row.midterm)}%`,
        weak.quiz && `quiz average ${number(row.quiz)}%`,
        weak.assignment && `assignment average ${number(row.assignment)}%`,
    ];
    const record = [
        student.cgpa != null && student.cgpa < RISK_LIMITS.cgpa && `previous CGPA ${student.cgpa}`,
        student.backlogs > RISK_LIMITS.backlogs && plural(student.backlogs, "backlog"),
    ];
    const line = (parts) => {
        const text = parts.filter(Boolean).join(" · ");
        return text && text[0].toUpperCase() + text.slice(1);
    };
    return [
        weak.attendance && `Attendance ${row.attendance}% (required ${RISK_LIMITS.attendance}%)`,
        line(marks),
        line(record),
    ].filter(Boolean);
}

/**
 * At most three actions, for the highest-risk course that has a weak area.
 * `ranked` are the course rows, highest risk first.
 */
export function recommendedActions(student, ranked, status) {
    const target = ranked.find((row) => Object.values(weaknesses(row)).some(Boolean));
    const row = target ?? ranked[0];
    if (!row) return [];

    const concern = Boolean(target) || status === "At Risk" || riskFactors(student, row).length > 0;
    if (!concern) return ["Keep up the good work"];

    const weak = weaknesses(row);
    const study = [];
    if (weak.attendance) study.push(`Attend all remaining classes of ${row.code}`);
    if (weak.midterm && weak.quiz) study.push("Revise midterm topics and practise quizzes");
    else if (weak.midterm) study.push(`Revise midterm topics of ${row.code}`);
    else if (weak.quiz) study.push(`Practise quizzes for ${row.code}`);
    if (weak.assignment) study.push(`Complete pending assignments of ${row.code}`);

    const meet = row.teacher ? [`Meet ${row.teacher} during office hours`] : [];
    const actions = [...study.slice(0, 3 - meet.length), ...meet];
    return actions.length ? actions : ["Check the details on My Prediction"];
}

/** "2h ago", "1 day ago". A plain date (no time) counts whole days. */
export function timeAgo(value, now = new Date()) {
    if (!value) return "Current"; // computed live, or no date on record
    const dateOnly = /^\d{4}-\d{2}-\d{2}$/.test(value);
    const then = new Date(dateOnly ? `${value}T00:00:00` : value);
    if (dateOnly) {
        const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
        const days = Math.round((today - then) / 86400000);
        return days <= 0 ? "Today" : `${plural(days, "day")} ago`;
    }
    const minutes = Math.max(0, Math.floor((now - then) / 60000));
    if (minutes < 60) return minutes < 1 ? "Just now" : `${minutes}m ago`;
    if (minutes < 1440) return `${Math.floor(minutes / 60)}h ago`;
    return `${plural(Math.floor(minutes / 1440), "day")} ago`;
}

const APPLICATION_STATUS = { pending: "pending", shortlisted: "shortlisted", accepted: "accepted", rejected: "not selected" };

/** The dashboard feed: risk and attendance first (urgent), then placement updates, newest first. */
export function notifications({ alerts, rows, applications, opportunities }, limit = 5) {
    const urgent = [
        ...(alerts?.alerts ?? []).map((a) => ({
            id: `risk-${a.courseId}`, tone: "urgent", at: null, // computed live, so it is current
            text: `At risk in ${a.course}. Early intervention recommended.`,
        })),
        ...rows.filter((r) => attendanceLevel(r.attendance) === "Short").map((r) => ({
            id: `attendance-${r.id}`, tone: "urgent", at: r.lastClassDate,
            text: `Attendance in ${r.code} is ${r.attendance}% (required ${RISK_LIMITS.attendance}%).`,
        })),
    ];
    const placements = [
        ...(applications ?? []).map((a) => ({
            id: `application-${a.id}`, tone: "info", at: a.updatedAt,
            text: `Your application for ${a.title} at ${a.company} is ${APPLICATION_STATUS[a.status] ?? a.status}.`,
        })),
        ...(opportunities ?? []).filter((o) => o.acceptingApplications && o.eligible && !o.myApplication).map((o) => ({
            id: `opportunity-${o.id}`, tone: "info", at: o.createdAt,
            text: `Internship open to you: ${o.title} at ${o.company}.`,
        })),
    ].sort((a, b) => new Date(b.at) - new Date(a.at));

    // keep room for placement news even when there are many alerts
    const shownUrgent = urgent.slice(0, Math.max(limit - Math.min(placements.length, 2), 0));
    return [...shownUrgent, ...placements.slice(0, limit - shownUrgent.length)];
}

/** The student's own report as CSV text (the Excel export API is for staff only). */
export function reportCsv({ student, studentId, totals, rows, prediction, factors, actions }) {
    const cell = (value) => {
        let text = value == null ? "" : String(value);
        if (typeof value === "string" && /^[=+\-@]/.test(text)) text = `'${text}`; // spreadsheet formula guard
        return /[",\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
    };
    const percent = (p) => (p == null ? "" : `${Math.round(p * 100)}%`);
    return [
        ["Student performance report"],
        ["Name", student.name],
        ["Student ID", studentId],
        ["Email", student.email],
        ["Department", student.department],
        ["Semester", student.semester],
        ["Previous CGPA", student.cgpa],
        ["Overall attendance", totals.attendance == null ? "" : `${totals.attendance}%`],
        ["Average marks", totals.averageMarks == null ? "" : `${totals.averageMarks}%`],
        ["AI prediction", prediction?.status ?? "No data"],
        ["Risk probability", percent(prediction?.risk_probability)],
        [],
        ["Code", "Course", "Teacher", "Attendance %", "Marks %", "AI status", "Risk probability"],
        ...rows.map((r) => [r.code, r.name, r.teacher ?? "Not assigned", r.attendance, round(r.marks),
            r.riskStatus ?? "No data", percent(r.risk)]),
        [],
        ["Key risk factors"],
        ...factors.map((f) => [f]),
        [],
        ["Recommended actions"],
        ...actions.map((a) => [a]),
    ].map((line) => line.map(cell).join(",")).join("\r\n");
}
