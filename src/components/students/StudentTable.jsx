import RiskBadge from "../prediction/RiskBadge";

export default function StudentTable({
    students,
    deleteStudent,
    editStudent,
    inspectStudent,
    readOnly = false
}) {
    const hasActions = !readOnly || Boolean(inspectStudent);
    const columns = hasActions ? 10 : 9;

    return (
        <div className="students-table">
            <div className="table-header">
                <h2>Students</h2>
            </div>

            <table>
                <thead>
                    <tr>
                        <th>Student ID</th>
                        <th>Name</th>
                        <th>Department</th>
                        <th>Semester</th>
                        <th>CGPA</th>
                        <th>Attendance</th>
                        <th>AI Risk</th>
                        <th>Survey</th>
                        <th>Email</th>
                        {hasActions && <th>Actions</th>}
                    </tr>
                </thead>

                <tbody>
                    {students.length > 0 ? (
                        students.map((student) => (
                            <tr key={student.id}>
                                <td>{student.studentCode ?? student.id}</td>
                                <td>{student.name}</td>
                                <td>{student.department ?? "—"}</td>
                                <td>{student.semester ?? "—"}</td>
                                <td>{student.cgpa ?? "—"}</td>
                                <td>{student.attendance != null ? `${student.attendance}%` : "—"}</td>
                                <td>
                                    <RiskBadge
                                        status={student.riskStatus}
                                        probability={student.riskProbability}
                                        compact
                                    />
                                </td>
                                <td>{student.hasCompletedBehavioralSurvey ? "Done" : "Pending"}</td>
                                <td>{student.email}</td>

                                {hasActions && (
                                    <td>
                                        <div className="row-actions">
                                        {inspectStudent && (
                                            <button
                                                className="edit-btn"
                                                onClick={() => inspectStudent(student)}
                                            >
                                                Inspect
                                            </button>
                                        )}
                                        {!readOnly && (
                                            <>
                                                <button
                                                    className="edit-btn"
                                                    onClick={() => editStudent(student)}
                                                >
                                                    Edit
                                                </button>

                                                <button
                                                    className="delete-btn"
                                                    onClick={() => deleteStudent(student)}
                                                >
                                                    Delete
                                                </button>
                                            </>
                                        )}
                                        </div>
                                    </td>
                                )}
                            </tr>
                        ))
                    ) : (
                        <tr>
                            <td colSpan={columns} style={{ textAlign: "center" }}>
                                No students found.
                            </td>
                        </tr>
                    )}
                </tbody>
            </table>
        </div>
    );
}
