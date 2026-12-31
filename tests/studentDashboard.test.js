import test from "node:test";
import assert from "node:assert/strict";

import {
    cgpaChange, cgpaHistory, courseRows, notifications, predictionNote, recommendedActions, reportCsv, riskFactors,
    summary, timeAgo,
} from "../src/components/student-dashboard/dashboardData.js";

const courses = [{ id: 1, code: "CS-302", name: "AI", teacherId: 9, teacher: "Dr. A" }];
const attendance = [{ courseId: 1, attendedClasses: 21, totalClasses: 50, lastClassDate: "2026-12-05" }];
const marks = [{ courseId: 1, total: 32, midtermMarks: 30, quizAvg: 34, assignmentAvg: 80 }];
const prediction = { status: "At Risk", risk_probability: 0.87, courses: [{ courseId: 1, status: "At Risk", risk_probability: 0.87 }] };
const student = { name: "S", cgpa: 1.8, backlogs: 2, semester: 6 };
const rows = courseRows(courses, attendance, marks, prediction);

test("course rows and totals come from the same records", () => {
    assert.equal(rows[0].attendance, 42);
    assert.equal(rows[0].risk, 0.87);
    assert.deepEqual(summary(rows, attendance, marks),
        { attendance: 42, shortSubjects: 1, subjectsWithAttendance: 1, averageMarks: 32, subjectsWithMarks: 1 });
    assert.equal(predictionNote(prediction), "Your course is at risk");
});

test("only true risk factors, and the teacher is always among the three actions", () => {
    assert.deepEqual(riskFactors(student, rows[0]),
        ["Attendance 42% (required 75%)", "Midterm 30% · quiz average 34%", "Previous CGPA 1.8 · 2 backlogs"]);
    assert.deepEqual(recommendedActions(student, rows, "At Risk"),
        ["Attend all remaining classes of CS-302", "Revise midterm topics and practise quizzes", "Meet Dr. A during office hours"]);
    const fine = { ...rows[0], attendance: 90, midterm: 70, quiz: 70 };
    assert.deepEqual(recommendedActions({ cgpa: 3, backlogs: 0 }, [fine], "On Track"), ["Keep up the good work"]);
});

test("CGPA history never invents semesters", () => {
    assert.deepEqual(cgpaHistory(student), [{ semester: 5, cgpa: 1.8 }]);
    assert.deepEqual(cgpaHistory({ cgpa: 3, semester: 1 }), []);
    assert.equal(cgpaChange(cgpaHistory(student)), null);
    const full = cgpaHistory({ cgpaHistory: [{ semester: 5, cgpa: 1.8 }, { semester: 4, cgpa: 2 }] });
    assert.deepEqual(cgpaChange(full), { delta: -0.2, since: 4 });
});

test("relative time", () => {
    const now = new Date("2026-12-07T12:00:00Z");
    assert.equal(timeAgo(null, now), "Current");
    assert.equal(timeAgo("2026-12-07T10:00:00Z", now), "2h ago");
    assert.equal(timeAgo("2026-12-06T10:00:00Z", now), "1 day ago");
    assert.equal(timeAgo("2026-12-05", new Date(2026, 11, 7, 12)), "2 days ago");
});

test("placement news keeps a place in a full feed", () => {
    const alerts = { alerts: [1, 2, 3, 4, 5, 6].map((n) => ({ courseId: n, course: `C${n}` })) };
    const items = notifications({ alerts, rows, applications: [], opportunities: [
        { id: 1, title: "Intern", company: "X", acceptingApplications: true, eligible: true, createdAt: "2026-12-01T00:00:00Z" },
    ] });
    assert.equal(items.length, 5);
    assert.equal(items.at(-1).tone, "info");
});

test("report CSV quotes commas and blocks formulas", () => {
    const csv = reportCsv({ student: { ...student, name: "=cmd, x" }, studentId: "STU-1",
        totals: summary(rows, attendance, marks), rows, prediction, factors: [], actions: [] });
    assert.match(csv, /Name,"'=cmd, x"/);
    assert.match(csv, /CS-302,AI,Dr\. A,42,32,At Risk,87%/);
});
