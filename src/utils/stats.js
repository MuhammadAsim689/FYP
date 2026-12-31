// Small calculations shared by the dashboards, reports and tables, so every screen counts the same way.

export const LOW_ATTENDANCE = 75;
export const GOOD_ATTENDANCE = 85;
export const PASS_MARK = 50;

// Mean of the values that exist. A missing value is left out - it is never counted as 0.
export function average(values) {
    const present = values.filter((v) => v != null && v !== "");
    return present.length ? present.reduce((sum, v) => sum + Number(v), 0) / present.length : null;
}

// Whole-number percentage, or null when no class has been held.
export function attendancePercent(attended, total) {
    return Number(total) > 0 ? Math.round((Number(attended) / Number(total)) * 100) : null;
}

export function attendanceLevel(percent) {
    if (percent == null) return null;
    if (percent >= GOOD_ATTENDANCE) return "Good";
    if (percent >= LOW_ATTENDANCE) return "Warning";
    return "Short";
}

export const isAtRisk = (student) => student.riskStatus === "At Risk";
export const isLowAttendance = (student) => student.attendance != null && student.attendance < LOW_ATTENDANCE;

// At-risk students, the most likely first.
export function mostAtRisk(students) {
    return students.filter(isAtRisk).sort((a, b) => (b.riskProbability ?? 0) - (a.riskProbability ?? 0));
}

// Who a teacher should look at: everyone at risk, then those who only have low attendance (lowest first).
export function needingAttention(students) {
    const lowOnly = students
        .filter((s) => !isAtRisk(s) && isLowAttendance(s))
        .sort((a, b) => a.attendance - b.attendance);
    return [...mostAtRisk(students), ...lowOnly];
}

// [{ department, total, atRisk }], the department with the most at-risk students first.
export function riskByDepartment(students) {
    const groups = new Map();
    for (const s of students) {
        const department = s.department || "No department";
        const group = groups.get(department) ?? { department, total: 0, atRisk: 0 };
        group.total += 1;
        if (isAtRisk(s)) group.atRisk += 1;
        groups.set(department, group);
    }
    return [...groups.values()].sort((a, b) => b.atRisk - a.atRisk || a.department.localeCompare(b.department));
}

// One student can have several alerts (one per course): staff badges and headings count students.
export const countStudents = (rows) => new Set(rows.map((r) => r.studentId)).size;

export const pendingApplications = (opportunities) =>
    opportunities.reduce((sum, o) => sum + (o.pendingCount ?? 0), 0);

// The "Student ID" column everywhere: the university code, falling back to the account number.
// Works for student rows ({ id }) and for records about a student ({ id, studentId }).
export const studentLabel = (row) => row.studentCode ?? row.studentId ?? row.id;

// The courses that appear in a list of attendance / marks records, for the course filter.
export function courseOptions(records) {
    const courses = new Map(records.map((r) => [r.courseId, r.course]));
    return [...courses].map(([id, name]) => ({ id, name })).sort((a, b) => a.name.localeCompare(b.name));
}
