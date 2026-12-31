import { useState } from "react";

import { marksApi } from "../../services/api";

const KINDS = [
    { key: "quiz", label: "Quiz", numbered: true },
    { key: "assignment", label: "Assignment", numbered: true },
    { key: "labAssignment", label: "Lab assignment", lab: true },
    { key: "midterm", label: "Midterm" },
    { key: "labMid", label: "Lab mid", lab: true },
];

const MAX_NUMBERED = 20; // the server's limit on quizzes / assignments per course

const SINGLE_FIELD ={ midterm: "midtermMarks", labAssignment: "labAssignmentAvg", labMid: "labMidAvg" };
const LIST_FIELD = { quiz: ["quizMarks", "quizAvg"], assignment: ["assignmentMarks", "assignmentAvg"] };

// A record saved as a plain average counts as one mark.
const listOf = (record, kind) => {
    if (!record) return [];
    const [listField, avgField] = LIST_FIELD[kind];
    return record[listField] ?? (record[avgField] != null ? [record[avgField]] : []);
};

const currentMark = (record, kind, number) => {
    if (!record) return null;
    if (kind in LIST_FIELD) return listOf(record, kind)[number - 1] ?? null;
    return record[SINGLE_FIELD[kind]] ?? null;
};

const isValid = (text) => text === "" || (!Number.isNaN(Number(text)) && Number(text) >= 0 && Number(text) <= 100);

export default function BulkMarksEntry({ courses, enrollments, students, marksRecords, onSaved }) {
    const [courseId, setCourseId] = useState(courses[0]?.id ?? "");
    const [kind, setKind] = useState("");
    const [pickedNumber, setPickedNumber] = useState(null);
    const [typed, setTyped] = useState({ key: "", values: {} });
    const [saving, setSaving] = useState(false);
    const [message, setMessage] = useState("");
    const [error, setError] = useState("");

    const course = courses.find((c) => String(c.id) === String(courseId));
    const kinds = KINDS.filter((k) => !k.lab || course?.hasLab);
    const kindInfo = KINDS.find((k) => k.key === kind);

    const byId = Object.fromEntries(students.map((s) => [s.id, s]));
    const roster = enrollments
        .filter((e) => String(e.courseId) === String(courseId) && byId[e.studentId])
        .map((e) => byId[e.studentId])
        .sort((a, b) => a.name.localeCompare(b.name));
    const recordOf = Object.fromEntries(
        marksRecords.filter((r) => String(r.courseId) === String(courseId)).map((r) => [r.studentId, r])
    );

    const highest = kindInfo?.numbered ? Math.max(0, ...roster.map((s) => listOf(recordOf[s.id], kind).length)) : 0;
    // Opens on the latest saved quiz / assignment; "Add new" moves to the next number.
    const number = kindInfo?.numbered
        ? Math.min(pickedNumber ?? Math.max(highest, 1), highest + 1, MAX_NUMBERED)
        : null;
    const label = kindInfo ? (kindInfo.numbered ? `${kindInfo.label} ${number}` : kindInfo.label) : "";

    const key = `${courseId}|${kind}|${number}`;
    const values = typed.key === key ? typed.values : {};
    const shown = (student) => {
        if (student.id in values) return values[student.id];
        const existing = currentMark(recordOf[student.id], kind, number);
        return existing == null ? "" : String(existing);
    };

    const reset = () => { setMessage(""); setError(""); };
    const setValue = (id, text) => { reset(); setTyped({ key, values: { ...values, [id]: text } }); };
    const chooseCourse = (id) => { reset(); setCourseId(id); setKind(""); setPickedNumber(null); };
    const chooseKind = (next) => { reset(); setKind(next); setPickedNumber(null); };

    const blockedFor = (student) => kindInfo?.numbered && listOf(recordOf[student.id], kind).length < number - 1;

    const moveDown = (event) => {
        if (event.key !== "Enter") return;
        event.preventDefault();
        const inputs = [...event.currentTarget.closest("table").querySelectorAll("input.bulk-mark:not(:disabled)")];
        inputs[inputs.indexOf(event.currentTarget) + 1]?.focus();
    };

    const save = async () => {
        const bad = roster.filter((s) => !blockedFor(s) && !isValid(shown(s)));
        if (bad.length > 0) {
            setError(`Marks must be between 0 and 100: ${bad.map((s) => s.name).join(", ")}.`);
            return;
        }
        const entries = roster
            .filter((s) => !blockedFor(s) && shown(s) !== "" && Number(shown(s)) !== currentMark(recordOf[s.id], kind, number))
            .map((s) => ({ studentId: s.id, mark: Number(shown(s)) }));
        if (entries.length === 0) {
            setMessage("Nothing to save - there are no new or changed marks.");
            return;
        }
        setSaving(true);
        reset();
        try {
            const result = await marksApi.bulk({ courseId: Number(courseId), assessment: kind, number, entries });
            setMessage(`Saved ${result.saved} mark${result.saved === 1 ? "" : "s"} for ${label}.`);
            setPickedNumber(number);
            setTyped({ key: "", values: {} });
            await onSaved();
        } catch (err) {
            setError(err.message);
        } finally {
            setSaving(false);
        }
    };

    if (courses.length === 0) {
        return (
            <>
                <div className="table-header"><h2>Enter Marks for the Class</h2></div>
                <p className="loading-text">No courses are assigned to you yet.</p>
            </>
        );
    }

    return (
        <div className="bulk-marks">
            <div className="table-header"><h2>Enter Marks for the Class</h2></div>

            <p className="bulk-step">Course</p>
            <select className="bulk-select" value={courseId} onChange={(e) => chooseCourse(e.target.value)}>
                {courses.map((c) => (
                    <option key={c.id} value={c.id}>{c.code} — {c.name}</option>
                ))}
            </select>

            <p className="bulk-step">Marks</p>
            <div className="bulk-kinds">
                {kinds.map((k) => (
                    <button
                        key={k.key}
                        className={`btn-filter${kind === k.key ? " active-kind" : ""}`}
                        aria-pressed={kind === k.key}
                        onClick={() => chooseKind(k.key)}
                    >
                        {k.label}
                    </button>
                ))}
            </div>

            {kindInfo?.numbered && (
                <>
                    <p className="bulk-step">{kindInfo.label} number</p>
                    <div className="bulk-number">
                        <select
                            className="bulk-select"
                            value={number}
                            onChange={(e) => { reset(); setPickedNumber(Number(e.target.value)); }}
                        >
                            {Array.from({ length: Math.max(highest, number) }, (_, i) => i + 1).map((n) => (
                                <option key={n} value={n}>
                                    {kindInfo.label} {n}{n > highest ? " (new)" : ""}
                                </option>
                            ))}
                        </select>
                        <button
                            type="button"
                            className="btn-filter"
                            disabled={number > highest || highest >= MAX_NUMBERED}
                            onClick={() => { reset(); setPickedNumber(highest + 1); }}
                        >
                            + Add new {kindInfo.label.toLowerCase()}
                        </button>
                    </div>
                    {number > highest && (
                        <small className="count-note">Save {label} marks before adding the next one.</small>
                    )}
                </>
            )}

            {kindInfo && roster.length === 0 && <p className="loading-text">No students are enrolled in this course yet.</p>}

            {kindInfo && roster.length > 0 && (
                <>
                    <table className="bulk-table">
                        <thead>
                            <tr>
                                <th>Student ID</th>
                                <th>Name</th>
                                <th>Saved mark</th>
                                <th>{label} (%)</th>
                            </tr>
                        </thead>
                        <tbody>
                            {roster.map((s) => {
                                const saved = currentMark(recordOf[s.id], kind, number);
                                return (
                                    <tr key={s.id}>
                                        <td>{s.studentCode ?? s.id}</td>
                                        <td>{s.name}</td>
                                        <td>{saved ?? "—"}</td>
                                        <td>
                                            {blockedFor(s) ? (
                                                <small className="count-note">
                                                    Enter {kindInfo.label} {listOf(recordOf[s.id], kind).length + 1} first
                                                </small>
                                            ) : (
                                                <input
                                                    className={`bulk-mark${isValid(shown(s)) ? "" : " invalid"}`}
                                                    type="number"
                                                    min="0"
                                                    max="100"
                                                    step="any"
                                                    inputMode="decimal"
                                                    value={shown(s)}
                                                    onChange={(e) => setValue(s.id, e.target.value)}
                                                    onKeyDown={moveDown}
                                                    aria-label={`${label} mark for ${s.name}`}
                                                />
                                            )}
                                        </td>
                                    </tr>
                                );
                            })}
                        </tbody>
                    </table>

                    {message && <p className="survey-ok" role="status">{message}</p>}
                    {error && <p className="prediction-error" role="alert">{error}</p>}

                    <div className="bulk-submit">
                        <button className="btn-primary" onClick={save} disabled={saving}>
                            {saving ? "Saving..." : `Save ${label} marks`}
                        </button>
                    </div>
                </>
            )}
        </div>
    );
}
