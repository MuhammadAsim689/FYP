import { useId, useState } from "react";

const SINGLE_KEYS = ["midtermMarks", "labAssignmentAvg", "labMidAvg"];
const MAX_COUNT = 20; // the server's limit on quizzes / assignments per course

const emptyForm = {
    id: "",
    studentId: "",
    courseId: "",
    quizMarks: [],          // one entry per quiz conducted
    assignmentMarks: [],    // one entry per assignment conducted
    midtermMarks: "",
    labAssignmentAvg: "",
    labMidAvg: ""
};

const LISTS = [
    { key: "quizMarks", one: "Quiz", many: "quizzes" },
    { key: "assignmentMarks", one: "Assignment", many: "assignments" },
];

const SINGLES = [{ key: "midtermMarks", label: "Midterm Marks (%)" }];

const LAB_FIELDS = [
    { key: "labAssignmentAvg", label: "Lab Assignment Average (%)" },
    { key: "labMidAvg", label: "Lab Mid Marks (%)" },
];

// The form's starting values: empty, or those of the record being edited.
function formFor(record) {
    if (!record) return { marks: emptyForm, notConducted: new Set() };

    const marks = {
        id: record.id,
        studentId: record.studentId,
        courseId: record.courseId,
        // Records saved as a single average earlier appear as one mark carrying that average.
        quizMarks: record.quizMarks ?? (record.quizAvg != null ? [record.quizAvg] : []),
        assignmentMarks: record.assignmentMarks ?? (record.assignmentAvg != null ? [record.assignmentAvg] : []),
    };
    const notConducted = new Set();
    for (const key of SINGLE_KEYS) {
        marks[key] = record[key] ?? "";
        if (record[key] == null) notConducted.add(key);
    }
    return { marks, notConducted };
}

const average = (list) => {
    const nums = list.filter((v) => v !== "" && !Number.isNaN(Number(v))).map(Number);
    return nums.length ? Math.round((nums.reduce((a, b) => a + b, 0) / nums.length) * 100) / 100 : null;
};

// Every assessment is optional. For quizzes and assignments the teacher says how many were conducted and enters
// each mark; the server calculates the average. Zero conducted - or an empty midterm / lab field - is saved as
// "not held" (NULL), which the AI never treats as a score of 0.
export default function AddMarksForm({
    students,
    courses,
    enrollments,
    addMarks,
    editingMarks,
    updateMarks,
    onCancel
}) {
    // The page gives this form a new `key` for each record, so it starts from that record's values.
    const uid = useId(); // the add form and the edit pop-up can be on the page together
    const [initial] = useState(() => formFor(editingMarks));
    const [marks, setMarks] = useState(initial.marks);
    const [notConducted, setNotConducted] = useState(initial.notConducted);
    const [error, setError] = useState("");

    // Only offer courses the chosen student is actually enrolled in.
    const enrolledCourseIds = new Set(
        enrollments
            .filter((e) => String(e.studentId) === String(marks.studentId))
            .map((e) => e.courseId)
    );
    const courseOptions = courses.filter((c) => enrolledCourseIds.has(c.id));
    const selectedCourse = courses.find((c) => String(c.id) === String(marks.courseId));
    const showLabs = Boolean(selectedCourse?.hasLab) || SINGLE_KEYS.slice(1).some((k) => marks[k] !== "");

    const setMark = (key, value) => setMarks({ ...marks, [key]: value });

    const setCount = (key, count) => {
        const current = marks[key];
        setMarks({
            ...marks,
            [key]: Array.from({ length: count }, (_, i) => current[i] ?? ""),
        });
    };

    const setListMark = (key, index, value) =>
        setMarks({ ...marks, [key]: marks[key].map((v, i) => (i === index ? value : v)) });

    const toggleNotConducted = (key, checked) => {
        setNotConducted((prev) => {
            const next = new Set(prev);
            checked ? next.add(key) : next.delete(key);
            return next;
        });
        if (checked) setMark(key, ""); // never keep a stale number for an exam marked as not held
    };

    const handleReset = () => {
        setMarks(emptyForm);
        setNotConducted(new Set());
        setError("");
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        setError("");

        if (!marks.studentId || !marks.courseId) {
            setError("Please select both a student and a course.");
            return;
        }
        for (const { key, many } of LISTS) {
            if (marks[key].some((v) => v === "" || v == null)) {
                setError(`Enter a mark for every one of the ${many} you said were conducted, or lower the number.`);
                return;
            }
        }
        const anything =
            marks.quizMarks.length > 0 ||
            marks.assignmentMarks.length > 0 ||
            SINGLE_KEYS.some((k) => marks[k] !== "" && marks[k] != null);
        if (!anything) {
            setError("Enter at least one assessment that has been conducted.");
            return;
        }

        const ok = editingMarks ? await updateMarks(marks) : await addMarks(marks);
        if (ok && !editingMarks) handleReset();
    };

    const single = ({ key, label }) => (
        <div className="mark-field" key={key}>
            <label>{label}</label>
            <input
                type="number"
                min="0"
                max="100"
                step="0.1"
                placeholder={notConducted.has(key) ? "Not conducted yet" : "0 - 100, leave blank if not held"}
                value={marks[key]}
                disabled={notConducted.has(key)}
                onChange={(e) => setMark(key, e.target.value)}
            />
            <label className="not-conducted">
                <input
                    type="checkbox"
                    checked={notConducted.has(key)}
                    onChange={(e) => toggleNotConducted(key, e.target.checked)}
                />
                Not conducted yet
            </label>
        </div>
    );

    // "How many were conducted?" followed by one input per quiz / assignment.
    const listGroup = ({ key, one, many }) => {
        const list = marks[key];
        const avg = average(list);
        return (
            <div className="mark-field mark-list" key={key}>
                <label htmlFor={`${uid}-count-${key}`}>Number of {many} conducted</label>
                <select id={`${uid}-count-${key}`} value={list.length} onChange={(e) => setCount(key, Number(e.target.value))}>
                    <option value={0}>0 &ndash; none conducted yet</option>
                    {Array.from({ length: MAX_COUNT }, (_, i) => i + 1).map((n) => (
                        <option key={n} value={n}>{n}</option>
                    ))}
                </select>

                {list.length > 0 && (
                    <div className="mark-list-inputs">
                        {list.map((value, i) => (
                            <div key={i}>
                                <label htmlFor={`${uid}-${key}-${i}`}>{one} {i + 1} (%)</label>
                                <input
                                    id={`${uid}-${key}-${i}`}
                                    type="number"
                                    min="0"
                                    max="100"
                                    step="0.1"
                                    placeholder="0 - 100"
                                    value={value}
                                    onChange={(e) => setListMark(key, i, e.target.value)}
                                />
                            </div>
                        ))}
                    </div>
                )}
                <button
                    type="button"
                    className="btn-filter mark-add"
                    disabled={list.length >= MAX_COUNT}
                    onClick={() => setCount(key, list.length + 1)}
                >
                    + Add new {one.toLowerCase()}
                </button>
                {avg != null && (
                    <small className="mark-average">Average of {list.filter((v) => v !== "").length}: {avg}%</small>
                )}
            </div>
        );
    };

    return (
        <div className="add-marks-form">
            <h2>
                {editingMarks ? "Edit Marks" : "Add Marks"}
            </h2>

            <form onSubmit={handleSubmit}>
                <label>Student</label>
                <select
                    value={marks.studentId}
                    onChange={(e) => setMarks({ ...marks, studentId: e.target.value, courseId: "" })}
                    disabled={Boolean(editingMarks)}
                    required
                >
                    <option value="">Select student</option>
                    {students.map((s) => (
                        <option key={s.id} value={s.id}>
                            {s.name}{s.studentCode ? ` (${s.studentCode})` : ""}
                        </option>
                    ))}
                </select>

                <label>Course</label>
                <select
                    value={marks.courseId}
                    onChange={(e) => setMarks({ ...marks, courseId: e.target.value })}
                    disabled={Boolean(editingMarks) || !marks.studentId}
                    required
                >
                    <option value="">
                        {marks.studentId ? "Select course" : "Select a student first"}
                    </option>
                    {courseOptions.map((c) => (
                        <option key={c.id} value={c.id}>{c.name}</option>
                    ))}
                </select>

                {LISTS.map(listGroup)}
                {SINGLES.map(single)}
                {showLabs && LAB_FIELDS.map(single)}

                {error && <p className="survey-error" role="alert">{error}</p>}

                <button type="submit" className="save-btn">
                    {editingMarks ? "Update Marks" : "Save Marks"}
                </button>
                {editingMarks && (
                    <button type="button" className="btn-link" style={{ marginLeft: "14px" }}
                        onClick={onCancel}>
                        Cancel
                    </button>
                )}
            </form>
        </div>
    );
}
