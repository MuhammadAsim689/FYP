import { useEffect, useRef, useState } from "react";

import { attendanceApi } from "../../services/api";
import { formatDate } from "../../utils/dates";

const todayIso = () => new Date().toLocaleDateString("en-CA");

export default function ClassAttendanceChecklist({ courses, onSaved }) {
    const [courseId, setCourseId] = useState(courses[0]?.id ?? "");
    const [date, setDate] = useState(todayIso);
    const [loaded, setLoaded] = useState(null);
    const [present, setPresent] = useState({});
    const [saving, setSaving] = useState(false);
    const [importing, setImporting] = useState(false);
    const [message, setMessage] = useState("");
    const [error, setError] = useState("");
    const [importReport, setImportReport] = useState(null);
    const [history, setHistory] = useState([]);
    const [reloads, setReloads] = useState(0);
    const fileInput = useRef(null);

    const key = `${courseId}|${date}`;
    const loading = Boolean(courseId && date) && loaded?.key !== key;
    const sheet = loaded?.key === key ? loaded.sheet : null;
    const students = sheet?.students ?? [];

    useEffect(() => {
        if (!courseId || !date) return undefined;
        let stale = false;
        attendanceApi
            .sheet(courseId, date)
            .then((result) => {
                if (stale) return;
                setPresent(Object.fromEntries(result.students.map((s) => [s.studentId, s.present === true])));
                setLoaded({ key, sheet: result });
            })
            .catch((err) => {
                if (!stale) setLoaded({ key, error: err.message });
            });
        return () => { stale = true; };
    }, [courseId, date, key, reloads]);

    useEffect(() => {
        if (!courseId) return undefined;
        let stale = false;
        attendanceApi
            .history(courseId)
            .then((rows) => { if (!stale) setHistory(rows); })
            .catch(() => { if (!stale) setHistory([]); });
        return () => { stale = true; };
    }, [courseId, reloads]);

    const resetFeedback = () => {
        setMessage("");
        setError("");
        setImportReport(null);
    };

    const changeCourse = (value) => { resetFeedback(); setCourseId(value); };
    const changeDate = (value) => { resetFeedback(); setDate(value); };

    const presentCount = students.filter((s) => present[s.studentId]).length;
    const toggle = (id) => setPresent((prev) => ({ ...prev, [id]: !prev[id] }));
    const setAll = (value) => setPresent(Object.fromEntries(students.map((s) => [s.studentId, value])));

    const submit = async () => {
        if (presentCount === 0 && !window.confirm("Nobody is ticked as present. Save everyone as absent?")) return;
        setSaving(true);
        resetFeedback();
        try {
            const result = await attendanceApi.submitSession({
                courseId: Number(courseId),
                date,
                records: students.map((s) => ({ studentId: s.studentId, present: Boolean(present[s.studentId]) })),
            });
            setMessage(`Attendance saved for ${result.date}: ${result.present} present, ${result.absent} absent.`);
            setReloads((n) => n + 1);
            onSaved?.();
        } catch (err) {
            setError(err.message);
        } finally {
            setSaving(false);
        }
    };

    const importFile = async (event) => {
        const file = event.target.files?.[0];
        event.target.value = "";
        if (!file) return;
        setImporting(true);
        resetFeedback();
        try {
            const result = await attendanceApi.parseSheet(courseId, file);
            // All or nothing: a file with any unusable row is rejected, so a typo can never turn into "absent".
            if (result.problems.length === 0) {
                setPresent((prev) => ({
                    ...Object.fromEntries(Object.keys(prev).map((id) => [id, false])),
                    ...Object.fromEntries(result.records.map((r) => [r.studentId, r.present])),
                }));
            }
            setImportReport(result);
        } catch (err) {
            setError(err.message);
        } finally {
            setImporting(false);
        }
    };

    const downloadTemplate = async () => {
        resetFeedback();
        try {
            const course = courses.find((c) => String(c.id) === String(courseId));
            await attendanceApi.downloadTemplate(courseId, `${course?.code ?? "course"}_attendance.xlsx`);
        } catch (err) {
            setError(err.message);
        }
    };

    if (courses.length === 0) {
        return (
            <>
                <div className="table-header"><h2>Take Attendance</h2></div>
                <p className="loading-text">No courses are assigned to you yet.</p>
            </>
        );
    }

    return (
        <div className="attendance-checklist">
            <div className="table-header"><h2>Take Attendance</h2></div>

            <div className="toolbar checklist-controls">
                <label>
                    Course
                    <select value={courseId} onChange={(e) => changeCourse(e.target.value)}>
                        {courses.map((c) => (
                            <option key={c.id} value={c.id}>{c.code} — {c.name}</option>
                        ))}
                    </select>
                </label>
                <label>
                    Class date
                    <input type="date" value={date} max={todayIso()} onChange={(e) => e.target.value && changeDate(e.target.value)} />
                </label>
            </div>

            {history.length > 0 && (
                <div className="checklist-history">
                    <span>Recorded classes</span>
                    {history.slice(0, 10).map((h) => (
                        <button
                            key={h.date}
                            type="button"
                            className={h.date === date ? "active" : ""}
                            onClick={() => changeDate(h.date)}
                            title="Open this class to view or correct it"
                        >
                            {formatDate(h.date)} &middot; {h.present}/{h.students}
                        </button>
                    ))}
                </div>
            )}

            {sheet?.recorded && (
                <p className="checklist-note">Attendance for this date is already saved.</p>
            )}

            {loading ? (
                <p className="loading-text">Loading students...</p>
            ) : loaded?.error ? (
                <p className="prediction-error" role="alert">{loaded.error}</p>
            ) : students.length === 0 ? (
                <p className="loading-text">No students are enrolled in this course yet.</p>
            ) : (
                <>
                    <div className="toolbar" style={{ marginTop: 12 }}>
                        <div className="checklist-actions">
                            <button className="btn-filter" onClick={() => setAll(true)}>Select all</button>
                            <button className="btn-filter" onClick={() => setAll(false)}>Clear all</button>
                            <button className="btn-filter" onClick={downloadTemplate}><i className="bi bi-download" aria-hidden="true" /> Excel template</button>
                            <button className="btn-filter" onClick={() => fileInput.current?.click()} disabled={importing}>
                                {importing ? "Reading file..." : <><i className="bi bi-upload" aria-hidden="true" /> Import from Excel / CSV</>}
                            </button>
                            <input
                                ref={fileInput}
                                type="file"
                                accept=".xlsx,.csv"
                                onChange={importFile}
                                hidden
                            />
                        </div>
                        <strong className="checklist-count">
                            {presentCount} present · {students.length - presentCount} absent
                        </strong>
                    </div>

                    <table className="checklist-table">
                        <thead>
                            <tr>
                                <th style={{ width: 90 }}>
                                    <label className="checklist-check">
                                        <input
                                            type="checkbox"
                                            checked={presentCount === students.length}
                                            onChange={(e) => setAll(e.target.checked)}
                                            aria-label="Mark everyone present"
                                        />
                                        Present
                                    </label>
                                </th>
                                <th>Student ID</th>
                                <th>Name</th>
                            </tr>
                        </thead>
                        <tbody>
                            {students.map((s) => (
                                <tr key={s.studentId} className={present[s.studentId] ? "" : "checklist-absent"}>
                                    <td>
                                        <input
                                            type="checkbox"
                                            checked={Boolean(present[s.studentId])}
                                            onChange={() => toggle(s.studentId)}
                                            aria-label={`${s.name} present`}
                                        />
                                    </td>
                                    <td>{s.studentCode ?? s.studentId}</td>
                                    <td>{s.name}</td>
                                </tr>
                            ))}
                        </tbody>
                    </table>

                    {importReport && <ImportReport report={importReport} />}
                    {message && <p className="survey-ok" role="status">{message}</p>}
                    {error && <p className="prediction-error" role="alert">{error}</p>}

                    <div className="checklist-submit">
                        <button className="btn-primary" onClick={submit} disabled={saving}>
                            {saving ? "Saving..." : "Submit attendance"}
                        </button>
                    </div>
                </>
            )}
        </div>
    );
}

function ImportReport({ report }) {
    const { records, problems, notInFile } = report;
    if (problems.length > 0) {
        return (
            <div className="checklist-import checklist-import-error" role="alert">
                <p className="prediction-error">
                    <strong>The file was not imported.</strong> {problems.length} row{problems.length === 1 ? " has" : "s have"} a
                    problem. Fix {problems.length === 1 ? "it" : "them"} in Excel and upload the file again. The Status column
                    must contain only <strong>Present</strong> or <strong>Absent</strong>.
                </p>
                <ul>
                    {problems.slice(0, 20).map((p, i) => (
                        <li key={i}>Row {p.row}: {p.message}</li>
                    ))}
                    {problems.length > 20 && <li>…and {problems.length - 20} more.</li>}
                </ul>
            </div>
        );
    }
    return (
        <div className="checklist-import" role="status">
            <p>
                <strong>File read:</strong> {records.length} student{records.length === 1 ? "" : "s"} filled in
                ({records.filter((r) => r.present).length} present).
            </p>
            {notInFile.length > 0 && (
                <p>
                    {notInFile.length} enrolled student{notInFile.length === 1 ? " is" : "s are"} not in the file and are left unticked:{" "}
                    {notInFile.slice(0, 5).join(", ")}{notInFile.length > 5 ? `, and ${notInFile.length - 5} more` : ""}.
                </p>
            )}
        </div>
    );
}
