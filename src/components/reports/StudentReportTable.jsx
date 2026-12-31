import { studentLabel } from "../../utils/stats";

// The status and probability shown here come from the backend's XGBoost model.
export default function StudentReportTable({ students }) {
    const statusClass = (student) =>
        student.riskStatus === "At Risk"
            ? "status risk"
            : student.riskStatus === "On Track"
            ? "status excellent"
            : "status satisfactory";

    return (
        <div className="student-report-table">
            <div className="table-header">
                <h2>Student Performance Report</h2>
            </div>

            <table>
                <thead>
                    <tr>
                        <th>Student ID</th>
                        <th>Student Name</th>
                        <th>Department</th>
                        <th>Semester</th>
                        <th>CGPA</th>
                        <th>Attendance</th>
                        <th>AI Status</th>
                        <th>Risk Probability</th>
                        <th>Highest-Risk Course</th>
                    </tr>
                </thead>

                <tbody>
                    {students.length > 0 ? (
                        students.map((student) => (
                            <tr key={student.id}>
                                <td>{studentLabel(student)}</td>
                                <td>{student.name}</td>
                                <td>{student.department ?? "—"}</td>
                                <td>{student.semester ?? "—"}</td>
                                <td>{student.cgpa ?? "—"}</td>
                                <td>{student.attendance != null ? `${student.attendance}%` : "—"}</td>
                                <td>
                                    <span className={statusClass(student)}>
                                        {student.riskStatus ?? "No data"}
                                    </span>
                                </td>
                                <td>
                                    {student.riskProbability != null
                                        ? `${Math.round(student.riskProbability * 100)}%`
                                        : "—"}
                                </td>
                                <td>{student.riskCourse ?? "—"}</td>
                            </tr>
                        ))
                    ) : (
                        <tr>
                            <td colSpan="9" style={{ textAlign: "center" }}>
                                No students found.
                            </td>
                        </tr>
                    )}
                </tbody>
            </table>
        </div>
    );
}
