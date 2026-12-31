import { useState } from "react";

import { coursesApi } from "../../services/api";

// Shown once after an admin creates a student: the temporary password, the courses the student was
// enrolled in (and their teachers), and a way to fix courses that have no teacher yet.
export default function StudentCreatedPanel({ created, teachers, onDismiss, onTeacherAssigned }) {
    const [enrollments, setEnrollments] = useState(created.enrollments);
    const [pick, setPick] = useState({});
    const [busy, setBusy] = useState(null);
    const [error, setError] = useState("");

    const unassigned = enrollments.filter((e) => !e.teacherId);

    const assign = async (courseId) => {
        const teacherId = Number(pick[courseId]);
        if (!teacherId || busy) return;
        setBusy(courseId);
        setError("");
        try {
            await coursesApi.update(courseId, { teacherId });
            const teacher = teachers.find((t) => t.id === teacherId);
            setEnrollments((prev) =>
                prev.map((e) => (e.courseId === courseId ? { ...e, teacherId, teacher: teacher?.name } : e))
            );
            onTeacherAssigned?.();
        } catch (err) {
            setError(err.message);
        } finally {
            setBusy(null);
        }
    };

    return (
        <div className="created-panel" role="status">
            <strong>{created.name}&apos;s account was created.</strong>{" "}
            {created.password && (
                <>
                    Log in with <code>{created.email}</code> and the temporary password <code>{created.password}</code>.{" "}
                    This is the only time it is shown &mdash; note it down now.{" "}
                </>
            )}
            <button className="btn-link" onClick={onDismiss}>Dismiss</button>

            {enrollments.length > 0 ? (
                <>
                    <p style={{ margin: "12px 0 0" }}>Enrolled in:</p>
                    <ul>
                        {enrollments.map((e) => (
                            <li key={e.courseId}>
                                {e.code} &middot; {e.course} &mdash;{" "}
                                {e.teacherId ? `taught by ${e.teacher}` : <span className="warn-text">no teacher yet</span>}
                            </li>
                        ))}
                    </ul>
                    {enrollments.some((e) => e.teacherId) && (
                        <p style={{ margin: "8px 0 0" }}>
                            The student already appears in the list of each teacher above.
                        </p>
                    )}
                </>
            ) : (
                <p style={{ margin: "12px 0 0" }}>
                    Not enrolled in any course yet &mdash; use the Enrollments page to add courses.
                </p>
            )}

            {unassigned.map((e) => (
                <div className="created-warning" key={e.courseId}>
                    <strong>{e.course}</strong> has no teacher assigned, so no teacher can see {created.name} in this
                    course yet.
                    <div className="assign-row">
                        <select
                            value={pick[e.courseId] ?? ""}
                            onChange={(ev) => setPick((p) => ({ ...p, [e.courseId]: ev.target.value }))}
                            aria-label={`Teacher for ${e.course}`}
                        >
                            <option value="">Choose a teacher</option>
                            {teachers.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
                        </select>
                        <button className="btn-primary" onClick={() => assign(e.courseId)}
                            disabled={!pick[e.courseId] || busy === e.courseId}>
                            {busy === e.courseId ? "Assigning..." : "Assign teacher"}
                        </button>
                    </div>
                </div>
            ))}
            {error && <p className="prediction-error" role="alert">{error}</p>}
        </div>
    );
}
