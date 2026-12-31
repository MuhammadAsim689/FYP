import { studentLabel } from "../../utils/stats";

// A NULL assessment means "not conducted yet" - shown as such, never as 0.
const show = (value) => (value == null ? "—" : Number(Number(value).toFixed(1)));
const held = (value) =>
    value == null ? <span className="not-held">Not held</span> : Number(Number(value).toFixed(1));

// Letter grade from the overall percentage (display only - not the AI prediction).
const getGrade = (total) => {
    if (total == null) return "—";
    if (total >= 85) return "A";
    if (total >= 75) return "B";
    if (total >= 65) return "C";
    if (total >= 50) return "D";
    return "F";
};

const gradeClass = (grade) =>
    grade === "A" ? "grade-badge grade-a"
        : grade === "B" ? "grade-badge grade-b"
        : grade === "C" ? "grade-badge grade-c"
        : grade === "D" ? "grade-badge grade-d"
        : "grade-badge grade-f";

// Marks can be edited (by the course teacher) but never deleted.
export default function MarksTable({ marksRecords, editMarks, readOnly = false }) {
    return (
        <div className="marks-table">
            <div className="table-header">
                <h2>Marks Records</h2>
            </div>

            <table>
                <thead>
                    <tr>
                        <th>Student ID</th>
                        <th>Student Name</th>
                        <th>Course</th>
                        <th>Quiz</th>
                        <th>Assignment</th>
                        <th>Midterm</th>
                        <th>Lab Assign.</th>
                        <th>Lab Mid Marks</th>
                        <th>Overall %</th>
                        <th>Grade</th>
                        {!readOnly && <th>Actions</th>}
                    </tr>
                </thead>

                <tbody>
                    {marksRecords.length > 0 ? (
                        marksRecords.map((record) => {
                            const grade = getGrade(record.total);

                            return (
                                <tr key={record.id}>
                                    <td>{studentLabel(record)}</td>
                                    <td>{record.studentName}</td>
                                    <td>{record.course}</td>
                                    <td>
                                        {held(record.quizAvg)}
                                        {record.quizCount > 1 && <small className="count-note"> avg of {record.quizCount}</small>}
                                    </td>
                                    <td>
                                        {held(record.assignmentAvg)}
                                        {record.assignmentCount > 1 && <small className="count-note"> avg of {record.assignmentCount}</small>}
                                    </td>
                                    <td>{held(record.midtermMarks)}</td>
                                    <td>{show(record.labAssignmentAvg)}</td>
                                    <td>{show(record.labMidAvg)}</td>
                                    <td>{show(record.total)}</td>
                                    <td>
                                        <span className={gradeClass(grade)}>{grade}</span>
                                    </td>

                                    {!readOnly && (
                                        <td>
                                            <button
                                                className="edit-btn"
                                                onClick={() => editMarks(record)}
                                            >
                                                Edit
                                            </button>
                                        </td>
                                    )}
                                </tr>
                            );
                        })
                    ) : (
                        <tr>
                            <td colSpan={readOnly ? "10" : "11"} style={{ textAlign: "center" }}>
                                No marks records found.
                            </td>
                        </tr>
                    )}
                </tbody>
            </table>
        </div>
    );
}
