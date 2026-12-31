// Frontend logic tests: the counting, paging and role rules the screens share. Run with `npm test`.
import test from "node:test";
import assert from "node:assert/strict";

import {
    attendanceLevel, attendancePercent, average, countStudents, courseOptions, needingAttention,
    pendingApplications, riskByDepartment, studentLabel,
} from "../src/utils/stats.js";
import { paginate } from "../src/utils/paginate.js";
import { canAccessRoute, getMenuForRole } from "../src/utils/auth.js";
import {
    applicationStatuses, attendanceBands, cgpaBands, courseAverages, departmentRisk, riskSplit,
} from "../src/utils/chartData.js";
import { intakeFirst } from "../src/utils/enrollmentUtils.js";
import { credentialsCsv, csvCell, importableCount, problemsFirst } from "../src/utils/importUtils.js";

test("a missing value is left out of an average, never counted as 0", () => {
    assert.equal(average([4, null, 2, undefined, ""]), 3);
    assert.equal(average([null]), null);
    assert.equal(average([0, 2]), 1);
});

test("attendance is rounded once, so the table and the summary agree", () => {
    assert.equal(attendancePercent(846, 1000), 85);
    assert.equal(attendanceLevel(attendancePercent(846, 1000)), "Good");
    assert.equal(attendanceLevel(84), "Warning");
    assert.equal(attendanceLevel(75), "Warning");
    assert.equal(attendanceLevel(74), "Short");
    assert.equal(attendancePercent(0, 0), null);
    assert.equal(attendanceLevel(null), null);
});

test("staff counts are students, not course alerts", () => {
    assert.equal(countStudents([{ studentId: 1 }, { studentId: 1 }, { studentId: 2 }]), 2);
});

test("students needing attention: at risk by probability, then low attendance", () => {
    const list = needingAttention([
        { id: 1, riskStatus: "On Track", attendance: 90 },
        { id: 2, riskStatus: "On Track", attendance: 60 },
        { id: 3, riskStatus: "At Risk", riskProbability: 0.7, attendance: 50 },
        { id: 4, riskStatus: "At Risk", riskProbability: 0.9, attendance: 95 },
        { id: 5, riskStatus: null, attendance: null },
    ]);
    assert.deepEqual(list.map((s) => s.id), [4, 3, 2]); // each student once
});

test("risk is grouped by department", () => {
    assert.deepEqual(
        riskByDepartment([
            { department: "SE", riskStatus: "On Track" },
            { department: "CS", riskStatus: "At Risk" },
            { department: null, riskStatus: "On Track" },
        ]),
        [
            { department: "CS", total: 1, atRisk: 1 },
            { department: "No department", total: 1, atRisk: 0 },
            { department: "SE", total: 1, atRisk: 0 },
        ]
    );
});

test("the Student ID column shows the university code", () => {
    assert.equal(studentLabel({ id: 7, studentCode: "FA25-001" }), "FA25-001");
    assert.equal(studentLabel({ id: 7 }), 7);                          // a student row
    assert.equal(studentLabel({ id: 500, studentId: 7 }), 7);          // a record: never the record number
});

test("pending applications and course filter options", () => {
    assert.equal(pendingApplications([{ pendingCount: 2 }, { pendingCount: 0 }, {}]), 2);
    assert.deepEqual(
        courseOptions([{ courseId: 2, course: "B" }, { courseId: 1, course: "A" }, { courseId: 2, course: "B" }]),
        [{ id: 1, name: "A" }, { id: 2, name: "B" }]
    );
});

test("paging slices the rows and stays inside the range", () => {
    const rows = Array.from({ length: 53 }, (_, i) => i);
    const last = paginate(rows, 3, 25);
    assert.deepEqual([last.rows.length, last.page, last.pages, last.from, last.to], [3, 3, 3, 51, 53]);
    assert.equal(paginate(rows, 99, 25).page, 3);
    assert.equal(paginate(rows, 0, 25).page, 1);
    assert.deepEqual(paginate([], 1, 25), { rows: [], page: 1, pages: 1, total: 0, from: 0, to: 0 });
});

test("each role only reaches its own pages", () => {
    assert.ok(canAccessRoute("admin", "/admin/placements"));
    assert.ok(!canAccessRoute("student", "/admin/placements"));
    assert.ok(!canAccessRoute("teacher", "/student/placements"));
    assert.ok(!canAccessRoute("student", "/reports"));
    for (const role of ["admin", "teacher", "student"]) {
        for (const item of getMenuForRole(role)) {
            assert.ok(canAccessRoute(role, item.path), `${role} menu links to ${item.path} without access`);
        }
    }
});

test("graph figures are counted from the records", () => {
    const students = [
        { department: "CS", riskStatus: "At Risk", attendance: 60, cgpa: 1.9 },
        { department: "CS", riskStatus: "On Track", attendance: 80, cgpa: 3.5 },
        { department: "SE", riskStatus: "On Track", attendance: 90, cgpa: 4 },
        { department: "SE", riskStatus: null, attendance: null, cgpa: null },
    ];
    assert.deepEqual(riskSplit(students).map((p) => p.value), [1, 2, 1]);
    assert.deepEqual(riskSplit(students.slice(0, 3)).map((p) => p.label), ["At Risk", "On Track"]);
    assert.deepEqual(departmentRisk(students).map((d) => [d.department, d.atRisk, d.onTrack]), [["CS", 1, 1], ["SE", 0, 2]]);
    assert.deepEqual(attendanceBands(students).map((b) => b.value), [1, 1, 1]);
    assert.deepEqual(cgpaBands(students).map((b) => b.value), [1, 0, 0, 0, 2]);
    assert.deepEqual(
        courseAverages([
            { courseId: 1, course: "A", total: 40 }, { courseId: 1, course: "A", total: 51 },
            { courseId: 2, course: "B", total: 90 }, { courseId: 3, course: "C", total: null },
        ]),
        [{ label: "B", value: 90 }, { label: "A", value: 45.5 }]
    );
    assert.deepEqual(applicationStatuses([{ status: "accepted" }, { status: "pending" }, { status: "pending" }])
        .map((s) => s.value), [2, 0, 1, 0]);
});

test("enrollment lists the course's intake first and drops nobody", () => {
    const list = intakeFirst(
        [{ id: 1, department: "SE", semester: 2 }, { id: 2, department: "computer science", semester: 1 }, { id: 3 }],
        { department: "Computer Science", semester: 1 });
    assert.deepEqual(list.map((s) => s.id), [2, 1, 3]);
});

test("bulk upload: errors first, nothing to save while a row is wrong", () => {
    assert.equal(importableCount({ create: 2, update: 3, error: 0 }), 5);
    assert.equal(importableCount({ create: 2, update: 3, error: 1 }), 0);
    const rows = [{ row: 2, errors: [] }, { row: 3, errors: ["x"] }];
    assert.deepEqual(problemsFirst(rows).map((r) => r.row), [3, 2]);
});

test("the password file cannot smuggle in spreadsheet formulas", () => {
    assert.equal(csvCell("=1+1"), "'=1+1");
    assert.equal(csvCell('Ali, "A"'), '"Ali, ""A"""');
    const csv = credentialsCsv([{ studentCode: "S1", name: "@cmd", email: "a@b.co", temporaryPassword: "Abc123def456" }]);
    assert.equal(csv.split("\r\n")[1], "S1,'@cmd,a@b.co,Abc123def456");
});

