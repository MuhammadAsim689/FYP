import { useCallback, useEffect, useState } from "react";

import Sidebar from "../components/Sidebar";
import Navbar from "../components/Navbar";

import MarksTable from "../components/marks/MarksTable";
import AddMarksForm from "../components/marks/AddMarksForm";
import BulkMarksEntry from "../components/marks/BulkMarksEntry";
import CourseImport from "../components/imports/CourseImport";
import Modal from "../components/common/Modal";
import Pagination from "../components/common/Pagination";
import RecordFilters from "../components/common/RecordFilters";
import { matchesSearch } from "../components/common/searchUtils";

import { marksApi, studentsApi, coursesApi, enrollmentsApi } from "../services/api";
import { getUserRole } from "../utils/auth";
import { PASS_MARK, average, countStudents, courseOptions } from "../utils/stats";
import usePagination from "../utils/usePagination";

import "../styles/Marks.css";

const SEARCH_FIELDS = ["studentName", "studentCode", "course"];

// All marks are percentages (0-100). A blank / "not conducted yet" field is sent as null,
// never 0, so the AI knows the assessment has not taken place.
const toNumberOrNull = (value) => (value === "" || value == null ? null : Number(value));

// Quizzes and assignments go as lists of the individual marks; the server calculates the averages.
const toMarkFields = (m) => ({
    quizMarks: (m.quizMarks ?? []).map(Number),
    assignmentMarks: (m.assignmentMarks ?? []).map(Number),
    midtermMarks: toNumberOrNull(m.midtermMarks),
    labAssignmentAvg: toNumberOrNull(m.labAssignmentAvg),
    labMidAvg: toNumberOrNull(m.labMidAvg),
});

// Admins can look at every mark but never change one. Only the teacher of a course
// (the server enforces this too) can enter or edit its assessment marks.
export default function Marks() {
    const role = getUserRole();
    const canEdit = role === "teacher";
    const isStaff = canEdit || role === "admin";

    const [marksRecords, setMarksRecords] = useState([]);
    const [students, setStudents] = useState([]);
    const [courses, setCourses] = useState([]);
    const [enrollments, setEnrollments] = useState([]);
    const [entryMode, setEntryMode] = useState("class"); // "class" | "single" | "excel"
    const [editingMarks, setEditingMarks] = useState(null);
    const [query, setQuery] = useState("");
    const [courseId, setCourseId] = useState("");
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    const loadData = useCallback(() => {
        let request;
        if (canEdit) {
            // The server scopes every one of these lists: a teacher only receives their
            // own courses, the students enrolled in them, and those courses' marks.
            request = Promise.all([marksApi.list(), studentsApi.list(), coursesApi.list(), enrollmentsApi.list()])
                .then(([records, studentList, courseList, enrollmentList]) => {
                    setMarksRecords(records);
                    setStudents(studentList);
                    setCourses(courseList);
                    setEnrollments(enrollmentList);
                });
        } else if (isStaff) {
            request = marksApi.list().then(setMarksRecords); // admin: read-only overview
        } else {
            request = studentsApi
                .me()
                .then((me) => marksApi.list(`?studentId=${me.id}`))
                .then(setMarksRecords);
        }
        return request.catch((err) => setError(err.message)).finally(() => setLoading(false));
    }, [canEdit, isStaff]);

    useEffect(() => {
        loadData();
    }, [loadData]);

    const addMarks = async (newMarks) => {
        try {
            await marksApi.create({
                studentId: Number(newMarks.studentId),
                courseId: Number(newMarks.courseId),
                ...toMarkFields(newMarks),
            });
            alert("Marks Added Successfully!");
            loadData();
            return true;
        } catch (err) {
            alert(err.message);
            return false;
        }
    };

    const updateMarks = async (updatedMarks) => {
        try {
            await marksApi.update(updatedMarks.id, toMarkFields(updatedMarks));
            alert("Marks Updated Successfully!");
            setEditingMarks(null);
            loadData();
            return true;
        } catch (err) {
            alert(err.message);
            return false;
        }
    };

    // The summary cards and the table always describe the same filtered records.
    const shown = marksRecords.filter(
        (r) => (!courseId || String(r.courseId) === courseId) && matchesSearch(r, query, SEARCH_FIELDS)
    );
    const scored = shown.filter((r) => r.total != null);
    const averageMarks = average(scored.map((r) => r.total));
    const passed = scored.filter((r) => Number(r.total) >= PASS_MARK).length;
    const page = usePagination(shown, `${query}|${courseId}`);

    return (
        <div className="dashboard">
            <Sidebar />

            <div className="main-content">
                <Navbar />

                <div className="content">
                    <div className="page-header">
                        <h1>Marks {canEdit ? "Management" : "Overview"}</h1>
                        <p>
                            {canEdit
                                ? "Enter marks for a whole class or one student, or upload them from Excel."
                                : role === "admin"
                                    ? "Read-only overview of all marks. Teachers enter and edit marks for their own courses."
                                    : "Your marks in each subject."}
                        </p>
                    </div>

                    {loading ? (
                        <p className="loading-text">Loading marks...</p>
                    ) : error ? (
                        <p className="loading-text">{error}</p>
                    ) : (
                        <>
                            {canEdit && (
                                <div className="card">
                                    <div className="entry-tabs" role="tablist">
                                        <button type="button" role="tab" aria-selected={entryMode === "class"}
                                            className={entryMode === "class" ? "active" : ""}
                                            onClick={() => setEntryMode("class")}>
                                            Whole class
                                        </button>
                                        <button type="button" role="tab" aria-selected={entryMode === "single"}
                                            className={entryMode === "single" ? "active" : ""}
                                            onClick={() => setEntryMode("single")}>
                                            One student
                                        </button>
                                        <button type="button" role="tab" aria-selected={entryMode === "excel"}
                                            className={entryMode === "excel" ? "active" : ""}
                                            onClick={() => setEntryMode("excel")}>
                                            Upload Excel
                                        </button>
                                    </div>

                                    {/* All stay mounted, so switching tabs does not lose what was typed. */}
                                    <div hidden={entryMode !== "class"}>
                                        <BulkMarksEntry
                                            courses={courses}
                                            enrollments={enrollments}
                                            students={students}
                                            marksRecords={marksRecords}
                                            onSaved={loadData}
                                        />
                                    </div>
                                    <div hidden={entryMode !== "single"}>
                                        <AddMarksForm
                                            students={students}
                                            courses={courses}
                                            enrollments={enrollments}
                                            addMarks={addMarks}
                                        />
                                    </div>
                                    <div hidden={entryMode !== "excel"}>
                                        <CourseImport courses={courses} onImported={loadData} />
                                    </div>
                                </div>
                            )}

                            <div className="marks-summary">
                                <div className="marks-summary-card">
                                    <h3>Course Results</h3>
                                    <h2>{shown.length}</h2>
                                    <p>{isStaff ? `${countStudents(shown)} student(s)` : "One per subject"}</p>
                                </div>

                                <div className="marks-summary-card">
                                    <h3>Average Marks</h3>
                                    <h2>{averageMarks == null ? "—" : Math.round(averageMarks)}</h2>
                                    <p>Out of 100</p>
                                </div>

                                <div className="marks-summary-card success">
                                    <h3>Passed Results</h3>
                                    <h2>{passed}</h2>
                                    <p>{PASS_MARK} or above, on assessments held so far</p>
                                </div>

                                <div className="marks-summary-card danger">
                                    <h3>Failed Results</h3>
                                    <h2>{scored.length - passed}</h2>
                                    <p>Below {PASS_MARK}, on assessments held so far</p>
                                </div>
                            </div>

                            <div className="card">
                                {isStaff && (
                                    <RecordFilters query={query} onQuery={setQuery} courseId={courseId}
                                        onCourse={setCourseId} courses={courseOptions(marksRecords)} />
                                )}
                                <MarksTable marksRecords={page.rows} editMarks={setEditingMarks} readOnly={!canEdit} />
                                <Pagination view={page} />
                            </div>

                            {editingMarks && (
                                <Modal label={`Edit marks of ${editingMarks.studentName}`}
                                    onClose={() => setEditingMarks(null)}>
                                    <AddMarksForm
                                        key={editingMarks.id}
                                        students={students}
                                        courses={courses}
                                        enrollments={enrollments}
                                        editingMarks={editingMarks}
                                        updateMarks={updateMarks}
                                        onCancel={() => setEditingMarks(null)}
                                    />
                                </Modal>
                            )}
                        </>
                    )}
                </div>
            </div>
        </div>
    );
}
