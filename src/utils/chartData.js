// The numbers behind the admin dashboard graphs. Everything is counted from real records.
import { attendanceLevel, average, isAtRisk, riskByDepartment } from "./stats.js";

// Students by AI status. "No data" appears only when some student has no prediction.
export function riskSplit(students) {
    const atRisk = students.filter(isAtRisk).length;
    const onTrack = students.filter((s) => s.riskStatus === "On Track").length;
    const parts = [
        { label: "At Risk", value: atRisk },
        { label: "On Track", value: onTrack },
        { label: "No data", value: students.length - atRisk - onTrack },
    ];
    return parts.filter((p) => p.value > 0 || p.label !== "No data");
}

export function departmentRisk(students) {
    return riskByDepartment(students).map((d) => ({ ...d, onTrack: d.total - d.atRisk }));
}

// Students by their overall attendance.
export function attendanceBands(students) {
    const levels = students.map((s) => attendanceLevel(s.attendance));
    return [
        { label: "Short (below 75%)", level: "Short" },
        { label: "Warning (75–84%)", level: "Warning" },
        { label: "Good (85% and up)", level: "Good" },
    ].map(({ label, level }) => ({ label, value: levels.filter((l) => l === level).length }));
}

const CGPA_BANDS = [
    { label: "Below 2.0", from: 0, to: 2 },
    { label: "2.0 – 2.49", from: 2, to: 2.5 },
    { label: "2.5 – 2.99", from: 2.5, to: 3 },
    { label: "3.0 – 3.49", from: 3, to: 3.5 },
    { label: "3.5 – 4.0", from: 3.5, to: Infinity },
];

export function cgpaBands(students) {
    const known = students.map((s) => s.cgpa).filter((v) => v != null);
    return CGPA_BANDS.map((b) => ({ label: b.label, value: known.filter((v) => v >= b.from && v < b.to).length }));
}

// Average overall mark of every course that has marks, best first.
export function courseAverages(marks) {
    const courses = new Map();
    for (const record of marks) {
        const entry = courses.get(record.courseId) ?? { label: record.course, totals: [] };
        entry.totals.push(record.total);
        courses.set(record.courseId, entry);
    }
    return [...courses.values()]
        .map(({ label, totals }) => ({ label, value: average(totals) }))
        .filter((c) => c.value != null)
        .map((c) => ({ label: c.label, value: Math.round(c.value * 10) / 10 }))
        .sort((a, b) => b.value - a.value);
}

export function applicationStatuses(applications) {
    return [
        ["pending", "Pending"],
        ["shortlisted", "Shortlisted"],
        ["accepted", "Accepted"],
        ["rejected", "Rejected"],
    ].map(([status, label]) => ({ label, value: applications.filter((a) => a.status === status).length }));
}
