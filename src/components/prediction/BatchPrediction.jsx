import { useEffect, useState } from "react";

import RiskBadge from "./RiskBadge";
import Pagination from "../common/Pagination";
import TableSearch from "../common/TableSearch";
import { matchesSearch } from "../common/searchUtils";

import { coursesApi, predictApi } from "../../services/api";
import { withMinimumDelay } from "../../utils/delay";
import usePagination from "../../utils/usePagination";

const SEARCH_FIELDS = ["studentName", "studentCode", "course"];

// Predict for many students in one go: everyone in the caller's scope, or one semester and / or one course.
// The server limits a teacher to their own courses; an admin can score the whole university.
export default function BatchPrediction({ role }) {
    const isTeacher = role === "teacher";

    const [courses, setCourses] = useState([]);
    const [semester, setSemester] = useState("");
    const [courseId, setCourseId] = useState("");
    const [run, setRun] = useState(null);
    const [query, setQuery] = useState("");
    const [onlyAtRisk, setOnlyAtRisk] = useState(false);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState("");

    useEffect(() => {
        coursesApi
            .list()
            .then(setCourses)
            .catch(() => setCourses([]));
    }, []);

    // Semesters are those of the courses in scope; choosing one narrows the course list to that semester's courses.
    const semesters = [...new Set(courses.map((c) => c.semester).filter((v) => v != null))].sort((a, b) => a - b);
    const courseOptions = semester ? courses.filter((c) => String(c.semester) === semester) : courses;

    const changeSemester = (value) => {
        setSemester(value);
        const chosen = courses.find((c) => String(c.id) === courseId);
        if (chosen && value && String(chosen.semester) !== value) setCourseId("");
    };

    const scopeLabel = (sem, cid) => {
        const course = courses.find((c) => String(c.id) === String(cid));
        const parts = [sem ? `Semester ${sem}` : isTeacher ? "All my students" : "All students"];
        if (course) parts.push(course.name);
        return parts.join(" · ");
    };

    const predict = async () => {
        if (busy) return;
        setBusy(true);
        setError("");
        setRun(null);
        try {
            const body = {};
            if (semester) body.semester = Number(semester);
            if (courseId) body.courseId = Number(courseId);
            const response = await withMinimumDelay(predictApi.many(body));
            setRun({ response, label: scopeLabel(semester, courseId) });
            setQuery("");
            setOnlyAtRisk(false);
        } catch (err) {
            setError(err.message);
        } finally {
            setBusy(false);
        }
    };

    const results = run ? [...run.response.results].sort((a, b) => b.risk_probability - a.risk_probability) : [];
    const visible = results.filter((r) => (!onlyAtRisk || r.status === "At Risk") && matchesSearch(r, query, SEARCH_FIELDS));
    const page = usePagination(visible, `${run?.label}|${query}|${onlyAtRisk}`);

    return (
        <div className="batch-prediction">
            <div className="prediction-card">
                <h2>{isTeacher ? "Predict many students at once" : "Predict for the whole university or one semester"}</h2>

                <div className="batch-controls">
                    <label>
                        Semester
                        <select value={semester} onChange={(e) => changeSemester(e.target.value)} disabled={busy}>
                            <option value="">{isTeacher ? "All semesters" : "All semesters (whole university)"}</option>
                            {semesters.map((n) => <option key={n} value={n}>Semester {n}</option>)}
                        </select>
                    </label>

                    <label>
                        Course
                        <select value={courseId} onChange={(e) => setCourseId(e.target.value)} disabled={busy}>
                            <option value="">{isTeacher ? "All my courses" : "All courses"}</option>
                            {courseOptions.map((c) => <option key={c.id} value={c.id}>{c.code} &mdash; {c.name}</option>)}
                        </select>
                    </label>

                    <button className="btn-primary" onClick={predict} disabled={busy}>
                        {busy ? "Predicting..." : "Generate predictions"}
                    </button>
                </div>

                {semester && courseOptions.length === 0 && (
                    <p className="batch-note">There are no courses in semester {semester}.</p>
                )}

                {error && <p className="prediction-error" role="alert">{error}</p>}
            </div>

            {busy && <p className="loading-text">Analyzing student performance...</p>}

            {run && (
                <div className="prediction-card batch-results">
                    <div className="batch-head">
                        <h2>{run.label}</h2>
                        <span className="batch-model">Model: {run.response.model_label}</span>
                    </div>

                    <div className="batch-tiles">
                        <div><strong>{run.response.students}</strong><span>Students</span></div>
                        <div><strong>{run.response.predicted}</strong><span>Predictions</span></div>
                        <div className="risk"><strong>{run.response.at_risk}</strong><span>At Risk</span></div>
                        <div className="ok"><strong>{run.response.on_track}</strong><span>On Track</span></div>
                    </div>

                    <p className="batch-note">
                        One row per student and course, highest risk first.{" "}
                        {run.response.saved
                            ? `${run.response.recorded} new or changed result(s) saved to the prediction history; unchanged ones are not stored twice.`
                            : "Shown here only; nothing was saved."}
                    </p>

                    {run.response.predicted === 0 ? (
                        <p className="loading-text">No students with enough data match this selection.</p>
                    ) : (
                        <>
                            <div className="batch-filter">
                                <TableSearch value={query} onChange={setQuery} placeholder="Find by name, Student ID or course" />
                                <button
                                    className={`btn-filter${onlyAtRisk ? " active" : ""}`}
                                    onClick={() => setOnlyAtRisk((v) => !v)}
                                    aria-pressed={onlyAtRisk}
                                >
                                    {onlyAtRisk ? "Showing at-risk only ✕" : `Show at-risk only (${run.response.at_risk})`}
                                </button>
                            </div>

                            <table className="batch-table">
                                <thead>
                                    <tr>
                                        <th>Student ID</th>
                                        <th>Name</th>
                                        <th>Course</th>
                                        <th>Course sem.</th>
                                        <th>Student sem.</th>
                                        <th>AI Status</th>
                                        <th>Stage</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    {visible.length > 0 ? page.rows.map((r) => (
                                        <tr key={`${r.studentId}-${r.courseId}`}>
                                            <td>{r.studentCode ?? r.studentId}</td>
                                            <td>{r.studentName}</td>
                                            <td>{r.course}</td>
                                            <td>{r.courseSemester ?? "—"}</td>
                                            <td>{r.semester ?? "—"}</td>
                                            <td><RiskBadge status={r.status} probability={r.risk_probability} compact /></td>
                                            <td>{r.stage}</td>
                                        </tr>
                                    )) : (
                                        <tr><td colSpan="7" style={{ textAlign: "center" }}>No rows match your search or filter.</td></tr>
                                    )}
                                </tbody>
                            </table>
                            <Pagination view={page} />
                        </>
                    )}
                </div>
            )}
        </div>
    );
}
