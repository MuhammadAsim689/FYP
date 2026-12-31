import { useCallback, useEffect, useState } from "react";

import Sidebar from "../components/Sidebar";
import Navbar from "../components/Navbar";
import StudentTable from "../components/students/StudentTable";
import AddStudentForm from "../components/students/AddStudentForm";
import StudentCreatedPanel from "../components/students/StudentCreatedPanel";
import StudentInspector from "../components/teacher/StudentInspector";
import ImportPanel from "../components/imports/ImportPanel";
import Modal from "../components/common/Modal";
import TableSearch from "../components/common/TableSearch";
import Pagination from "../components/common/Pagination";
import { matchesSearch } from "../components/common/searchUtils";

import { coursesApi, enrollmentsApi, importsApi, studentsApi, teachersApi } from "../services/api";
import { getUserRole } from "../utils/auth";
import { isAtRisk } from "../utils/stats";
import usePagination from "../utils/usePagination";

// Only admins create/edit/delete students. A teacher gets a read-only list that the
// server has already limited to students enrolled in their own courses, and can inspect any of them.
const SEARCH_FIELDS = ["name", "studentCode", "email", "department"];

const toPayload = (s) => ({
    name: s.name,
    email: s.email,
    studentCode: s.studentCode,
    department: s.department,
    semester: Number(s.semester),
    // blank stays blank (a student added by bulk upload may have no CGPA) - never 0
    cgpa: s.cgpa === "" || s.cgpa == null ? null : Number(s.cgpa),
    ...(s.courseIds ? { courseIds: s.courseIds } : {}),
});

export default function Students() {
    const role = getUserRole();
    const canManage = role === "admin";

    const [students, setStudents] = useState([]);
    // { student, enrolledIds } while the edit pop-up is open; enrolledIds is null until they have loaded
    const [editing, setEditing] = useState(null);
    const [importing, setImporting] = useState(false);
    const [inspected, setInspected] = useState(null);
    const [query, setQuery] = useState("");
    const [onlyAtRisk, setOnlyAtRisk] = useState(false);
    const [credentials, setCredentials] = useState(null);
    const [courses, setCourses] = useState([]);
    const [teachers, setTeachers] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    const loadStudents = useCallback(
        () =>
            studentsApi
                .list("?includeRisk=true")
                .then(setStudents)
                .catch((err) => setError(err.message))
                .finally(() => setLoading(false)),
        []
    );

    // Admin only: the course catalogue (to offer a new student's courses) and the teachers (to fix a missing one)
    const loadCourses = useCallback(
        () => coursesApi.list().then(setCourses).catch(() => setCourses([])),
        []
    );

    useEffect(() => {
        loadStudents();
        if (canManage) {
            loadCourses();
            teachersApi.list().then(setTeachers).catch(() => setTeachers([]));
        }
    }, [canManage, loadStudents, loadCourses]);

    // Edit opens a pop-up over the page, with the student's current courses ticked.
    const startEditing = (student) => {
        setEditing({ student, enrolledIds: null });
        enrollmentsApi
            .list(`?studentId=${student.id}`)
            .then((list) =>
                setEditing((now) =>
                    now?.student.id === student.id ? { student, enrolledIds: list.map((e) => e.courseId) } : now))
            .catch((err) => {
                setEditing(null);
                alert(err.message);
            });
    };

    const stopEditing = () => setEditing(null);

    const addStudent = async (newStudent) => {
        try {
            const created = await studentsApi.create(toPayload(newStudent));
            // The server generated a password; it is only ever shown here, once.
            setCredentials({
                name: created.name,
                email: created.email,
                password: created.temporaryPassword,
                enrollments: created.enrollments ?? [],
            });
            loadStudents();
            loadCourses();
            return true;
        } catch (err) {
            alert(err.message);
            return false;
        }
    };

    const deleteStudent = async (student) => {
        if (!window.confirm(`Delete ${student.name} and all of their marks, attendance and predictions?`)) return;
        try {
            await studentsApi.remove(student.id);
            setStudents((prev) => prev.filter((s) => s.id !== student.id));
        } catch (err) {
            alert(err.message);
        }
    };

    const updateStudent = async (updatedStudent) => {
        const removed = courses.filter(
            (c) => editing.enrolledIds.includes(c.id) && !updatedStudent.courseIds.includes(c.id));
        if (removed.length > 0 && !window.confirm(
            `Remove ${updatedStudent.name} from ${removed.map((c) => c.code).join(", ")}? ` +
            "Their marks and attendance for these courses are kept.")) {
            return false;
        }
        try {
            await studentsApi.update(updatedStudent.id, toPayload(updatedStudent));
            alert("Student Updated Successfully!");
            stopEditing();
            loadStudents();
            loadCourses(); // the student counts changed
            return true;
        } catch (err) {
            alert(err.message);
            return false;
        }
    };

    const visible = students.filter(
        (s) => (!onlyAtRisk || isAtRisk(s)) && matchesSearch(s, query, SEARCH_FIELDS)
    );
    const page = usePagination(visible, `${query}|${onlyAtRisk}`);

    return (
        <div className="dashboard">
            <Sidebar />

            <div className="main-content">
                <Navbar />

                <div className="content">
                    <div className="page-header with-action">
                        <div>
                            <h1>{canManage ? "Student Management" : "My Students"}</h1>
                            <p>
                                {canManage
                                    ? "Manage all registered students."
                                    : "Students enrolled in the courses you teach."}
                            </p>
                        </div>
                        {canManage && (
                            <button type="button" className="btn-primary" onClick={() => setImporting(true)}>
                                <i className="bi bi-upload" aria-hidden="true" /> Bulk upload (Excel)
                            </button>
                        )}
                    </div>

                    {credentials && (
                        <StudentCreatedPanel
                            key={credentials.email}
                            created={credentials}
                            teachers={teachers}
                            onDismiss={() => setCredentials(null)}
                            onTeacherAssigned={() => { loadCourses(); loadStudents(); }}
                        />
                    )}

                    {loading ? (
                        <p className="loading-text">Loading students...</p>
                    ) : error ? (
                        <p className="loading-text">{error}</p>
                    ) : (
                        <>
                            <div className="card">
                                <div className="toolbar">
                                    <TableSearch
                                        value={query}
                                        onChange={setQuery}
                                        placeholder="Find students by name, ID, email or department"
                                    />
                                    <button
                                        type="button"
                                        className={`btn-filter${onlyAtRisk ? " active" : ""}`}
                                        onClick={() => setOnlyAtRisk((v) => !v)}
                                        aria-pressed={onlyAtRisk}
                                    >
                                        {onlyAtRisk ? "Showing at-risk only ✕" : "Show at-risk only"}
                                    </button>
                                </div>
                                <StudentTable
                                    students={page.rows}
                                    deleteStudent={deleteStudent}
                                    editStudent={startEditing}
                                    inspectStudent={role === "teacher" ? setInspected : undefined}
                                    readOnly={!canManage}
                                />
                                <Pagination view={page} />
                            </div>

                            {canManage && (
                                <div className="card">
                                    <AddStudentForm addStudent={addStudent} courses={courses} />
                                </div>
                            )}
                        </>
                    )}

                    {inspected && <StudentInspector student={inspected} onClose={() => setInspected(null)} />}

                    {editing && (
                        <Modal label={`Edit ${editing.student.name}`} onClose={stopEditing}>
                            {editing.enrolledIds ? (
                                <AddStudentForm
                                    key={editing.student.id}
                                    editingStudent={editing.student}
                                    enrolledIds={editing.enrolledIds}
                                    courses={courses}
                                    updateStudent={updateStudent}
                                    onCancel={stopEditing}
                                />
                            ) : (
                                <p className="loading-text">Loading {editing.student.name}...</p>
                            )}
                        </Modal>
                    )}

                    {importing && (
                        <Modal label="Bulk upload students" wide onClose={() => setImporting(false)}>
                            <h2>Bulk Upload Students</h2>
                            <p className="modal-sub">
                                Add or update many students and enroll them in courses from one Excel or CSV file.
                                Teachers upload marks and attendance for their own courses.
                            </p>
                            <ImportPanel
                                downloadTemplate={importsApi.studentsTemplate}
                                upload={importsApi.students}
                                onImported={() => Promise.all([loadStudents(), loadCourses()])}
                            />
                        </Modal>
                    )}
                </div>
            </div>
        </div>
    );
}
