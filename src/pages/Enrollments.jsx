import { useEffect, useState } from "react";

import Sidebar from "../components/Sidebar";
import Navbar from "../components/Navbar";
import TableSearch from "../components/common/TableSearch";
import { matchesSearch } from "../components/common/searchUtils";
import Pagination from "../components/common/Pagination";

import { coursesApi, enrollmentsApi, studentsApi } from "../services/api";
import { intakeFirst } from "../utils/enrollmentUtils";
import { studentLabel } from "../utils/stats";
import usePagination from "../utils/usePagination";

import "../styles/CourseManagement.css";

const CONFIRM_ABOVE = 10; // enrolling more students than this at once asks first

// Admin course mapping: pick a course, tick the students to add. The list starts with everyone who is NOT yet
// enrolled (the course's own department and semester first); the filters only narrow it.
// A teacher can only ever see and grade students enrolled here.
export default function Enrollments() {
    const [courses, setCourses] = useState([]);
    const [students, setStudents] = useState([]);
    const [courseId, setCourseId] = useState("");
    const [enrollments, setEnrollments] = useState(null); // of the chosen course; null while loading
    const [view, setView] = useState("add"); // "add" | "enrolled"
    const [department, setDepartment] = useState("");
    const [semester, setSemester] = useState("");
    const [query, setQuery] = useState("");
    const [selected, setSelected] = useState(new Set());
    const [message, setMessage] = useState("");
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(true);
    const [busy, setBusy] = useState(false);

    useEffect(() => {
        Promise.all([coursesApi.list(), studentsApi.list()])
            .then(([c, s]) => {
                setCourses(c);
                setStudents(s);
            })
            .catch((err) => setError(err.message))
            .finally(() => setLoading(false));
    }, []);

    const loadEnrollments = (cid) =>
        enrollmentsApi
            .list(`?courseId=${cid}`)
            .then(setEnrollments)
            .catch((err) => setError(err.message));

    const chooseCourse = (cid) => {
        setCourseId(cid);
        setEnrollments(null);
        setSelected(new Set());
        setView("add");
        setMessage("");
        setError("");
        if (cid) loadEnrollments(cid);
    };

    const course = courses.find((c) => String(c.id) === String(courseId));
    const departments = [...new Set(students.map((s) => s.department).filter(Boolean))].sort();
    const semesters = [...new Set(students.map((s) => s.semester).filter((v) => v != null))].sort((a, b) => a - b);

    const enrollmentByStudent = new Map((enrollments ?? []).map((e) => [e.studentId, e]));
    const notEnrolled = students.filter((s) => !enrollmentByStudent.has(s.id));
    const enrolled = students.filter((s) => enrollmentByStudent.has(s.id));

    const visible = intakeFirst(view === "add" ? notEnrolled : enrolled, course).filter(
        (s) =>
            (!department || s.department === department) &&
            (!semester || String(s.semester) === semester) &&
            matchesSearch(s, query, ["name", "studentCode", "email"])
    );
    const allTicked = visible.length > 0 && visible.every((s) => selected.has(s.id));
    const page = usePagination(visible, `${courseId}|${view}|${department}|${semester}|${query}`);

    const toggle = (id) =>
        setSelected((prev) => {
            const next = new Set(prev);
            next.has(id) ? next.delete(id) : next.add(id);
            return next;
        });

    // Ticks or unticks everything that matches the filters; students ticked under other filters stay ticked.
    const toggleAll = () =>
        setSelected((prev) => {
            const next = new Set(prev);
            visible.forEach((s) => (allTicked ? next.delete(s.id) : next.add(s.id)));
            return next;
        });

    const refresh = async () => {
        await loadEnrollments(courseId);
        setCourses(await coursesApi.list()); // refresh the student counts
    };

    const enrollSelected = async () => {
        if (selected.size > CONFIRM_ABOVE &&
            !window.confirm(`Enroll ${selected.size} students in ${course.name}?`)) {
            return;
        }
        setBusy(true);
        setError("");
        setMessage("");
        try {
            const result = await enrollmentsApi.bulk({ courseId: Number(courseId), studentIds: [...selected] });
            const teacher = course.teacherId
                ? `They now appear on ${course.teacher}'s dashboard.`
                : "This course has no teacher yet, so no teacher sees them until you assign one.";
            setMessage(`Enrolled ${result.enrolled} student(s) in ${course.name}. ${teacher}`);
            setSelected(new Set());
            await refresh();
        } catch (err) {
            setError(err.message);
        } finally {
            setBusy(false);
        }
    };

    const remove = async (enrollment) => {
        if (!window.confirm(
            `Remove ${enrollment.studentName} from ${enrollment.course}? Their marks and attendance for it are kept.`)) {
            return;
        }
        setError("");
        try {
            await enrollmentsApi.remove(enrollment.id);
            setMessage(`Removed ${enrollment.studentName} from the course.`);
            await refresh();
        } catch (err) {
            setError(err.message);
        }
    };

    const tab = (key, label) => (
        <button type="button" role="tab" aria-selected={view === key} className={view === key ? "active" : ""}
            onClick={() => setView(key)}>
            {label}
        </button>
    );

    return (
        <div className="dashboard">
            <Sidebar />

            <div className="main-content">
                <Navbar />

                <div className="content">
                    <div className="page-header">
                        <h1>Course Enrollments</h1>
                        <p>Choose a course, tick students and enroll them.</p>
                    </div>

                    {loading ? (
                        <p className="loading-text">Loading...</p>
                    ) : (
                        <div className="card">
                            <div>
                                <label className="bulk-step" htmlFor="enrollment-course">Course</label>
                                <select id="enrollment-course" className="bulk-select" value={courseId}
                                    onChange={(e) => chooseCourse(e.target.value)}>
                                    <option value="">Select a course</option>
                                    {courses.map((c) => (
                                        <option key={c.id} value={c.id}>
                                            {c.code} - {c.name} ({c.teacher}) - {c.studentCount} enrolled
                                        </option>
                                    ))}
                                </select>
                            </div>

                            {error && <p className="prediction-error" role="alert">{error}</p>}
                            {message && <p className="survey-ok" role="status">{message}</p>}

                            {courseId && !enrollments && !error && <p className="loading-text">Loading students...</p>}

                            {courseId && enrollments && (
                                <>
                                    <div className="entry-tabs" role="tablist" style={{ marginTop: "18px" }}>
                                        {tab("add", `Not enrolled (${notEnrolled.length})`)}
                                        {tab("enrolled", `Enrolled (${enrolled.length})`)}
                                    </div>

                                    <div className="record-filters">
                                        <TableSearch value={query} onChange={setQuery}
                                            placeholder="Find students by name, ID or email" />
                                        <select value={department} onChange={(e) => setDepartment(e.target.value)}
                                            aria-label="Filter by department">
                                            <option value="">All departments</option>
                                            {departments.map((d) => <option key={d}>{d}</option>)}
                                        </select>
                                        <select value={semester} onChange={(e) => setSemester(e.target.value)}
                                            aria-label="Filter by semester">
                                            <option value="">All semesters</option>
                                            {semesters.map((s) => <option key={s} value={s}>Semester {s}</option>)}
                                        </select>
                                        {view === "add" && (
                                            <button type="button" className="btn-primary" onClick={enrollSelected}
                                                disabled={busy || selected.size === 0}>
                                                {busy ? "Enrolling..." : `Enroll selected (${selected.size})`}
                                            </button>
                                        )}
                                    </div>

                                    <div className="courses-table">
                                        <table>
                                            <thead>
                                                <tr>
                                                    {view === "add" && (
                                                        <th>
                                                            <input type="checkbox" checked={allTicked} onChange={toggleAll}
                                                                disabled={visible.length === 0}
                                                                aria-label="Select all matching students" />
                                                        </th>
                                                    )}
                                                    <th>Student ID</th>
                                                    <th>Name</th>
                                                    <th>Department</th>
                                                    <th>Semester</th>
                                                    {view === "enrolled" && <th>Actions</th>}
                                                </tr>
                                            </thead>
                                            <tbody>
                                                {page.rows.map((s) => (
                                                    <tr key={s.id}>
                                                        {view === "add" && (
                                                            <td>
                                                                <input type="checkbox" checked={selected.has(s.id)}
                                                                    onChange={() => toggle(s.id)}
                                                                    aria-label={`Select ${s.name}`} />
                                                            </td>
                                                        )}
                                                        <td>{studentLabel(s)}</td>
                                                        <td>{s.name}</td>
                                                        <td>{s.department ?? "—"}</td>
                                                        <td>{s.semester ?? "—"}</td>
                                                        {view === "enrolled" && (
                                                            <td>
                                                                <button type="button" className="delete-btn"
                                                                    onClick={() => remove(enrollmentByStudent.get(s.id))}>
                                                                    Remove
                                                                </button>
                                                            </td>
                                                        )}
                                                    </tr>
                                                ))}
                                                {visible.length === 0 && (
                                                    <tr>
                                                        <td colSpan="5" style={{ textAlign: "center" }}>
                                                            {query || department || semester
                                                                ? "No students match your search or filters."
                                                                : view === "add"
                                                                    ? "Every student is already enrolled in this course."
                                                                    : "No students are enrolled in this course yet."}
                                                        </td>
                                                    </tr>
                                                )}
                                            </tbody>
                                        </table>
                                    </div>
                                    <Pagination view={page} />
                                </>
                            )}
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}
