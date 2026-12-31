// Presentational form for admins and teachers: choose a student and a course, then generate the model's prediction.
// (The what-if simulator is a student feature - see StudentPrediction.) The page owns the state and talks to the API.
// `students` is already scoped by the server: the whole university for admins, only enrolled students for teachers.
import { useState } from "react";

import TableSearch from "../common/TableSearch";
import { matchesSearch } from "../common/searchUtils";

const STUDENT_SEARCH_FIELDS = ["name", "studentCode", "email"];

export default function PredictionForm({
    students,
    courses,
    studentId,
    courseId,
    save,
    saveLocked = false,
    busy,
    error,
    onStudentChange,
    onCourseChange,
    onSaveChange,
    onSubmit,
}) {
    const [query, setQuery] = useState("");

    // Keep the currently selected student in the list even if the search no longer matches them.
    const matches = students.filter(
        (s) => String(s.id) === String(studentId) || matchesSearch(s, query, STUDENT_SEARCH_FIELDS)
    );
    const found = students.filter((s) => matchesSearch(s, query, STUDENT_SEARCH_FIELDS)).length;

    return (
        <div className="prediction-card">
            <h2>Student</h2>

            {/* Enter in the search box must not submit the prediction form. */}
            <form onSubmit={onSubmit} onKeyDown={(e) => { if (e.key === "Enter" && e.target.type === "search") e.preventDefault(); }}>
                <TableSearch value={query} onChange={setQuery} placeholder="Search by name, Student ID or email" />
                {query.trim() && (
                    <p className="prediction-hint prediction-search-count" aria-live="polite">
                        {found ? `${found} student${found === 1 ? "" : "s"} found` : "No student matches your search."}
                    </p>
                )}

                <label htmlFor="pred-student">Student</label>
                <select id="pred-student" value={studentId} onChange={(e) => onStudentChange(e.target.value)}>
                    <option value="">Select a student</option>
                    {matches.map((s) => (
                        <option key={s.id} value={s.id}>
                            {s.studentCode ? `${s.name} (${s.studentCode})` : s.name}
                        </option>
                    ))}
                </select>

                {studentId && (
                    <>
                        <label htmlFor="pred-course">Course</label>
                        <select
                            id="pred-course"
                            value={courseId}
                            onChange={(e) => onCourseChange(e.target.value)}
                            disabled={courses.length === 0}
                        >
                            {courses.length === 0 && <option value="">No courses</option>}
                            {courses.map((c) => (
                                <option key={c.id} value={c.id}>{c.name}</option>
                            ))}
                        </select>
                        {courses.length === 0 && (
                            <p className="prediction-hint">
                                This student is not enrolled in any course yet, so there is nothing to predict.
                            </p>
                        )}
                        <p className="prediction-hint">
                            The prediction uses the student&apos;s recorded marks, attendance and behavioural profile.
                            Marks that have not been recorded yet are not guessed.
                        </p>
                    </>
                )}

                {studentId && (
                    <label className="prediction-save">
                        <input
                            type="checkbox"
                            checked={save || saveLocked}
                            disabled={saveLocked}
                            onChange={(e) => onSaveChange(e.target.checked)}
                        />
                        {saveLocked
                            ? "This prediction is saved to the student's history so you can give feedback on it"
                            : "Save this prediction to the student's history"}
                    </label>
                )}

                {error && <p className="prediction-error" role="alert">{error}</p>}

                <button type="submit" className="save-btn" disabled={busy || !studentId || !courseId}>
                    {busy ? "Analyzing..." : "Generate Prediction"}
                </button>
            </form>
        </div>
    );
}
