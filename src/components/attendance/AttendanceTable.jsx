import { formatDate } from "../../utils/dates";
import { attendanceLevel, attendancePercent, studentLabel } from "../../utils/stats";

export default function AttendanceTable({ attendanceRecords }) {
    return (
        <div className="attendance-table">
            <div className="table-header">
                <h2>Attendance Records</h2>
            </div>

            <table>
                <thead>
                    <tr>
                        <th>Student ID</th>
                        <th>Student Name</th>
                        <th>Course</th>
                        <th>Total Classes</th>
                        <th>Attended</th>
                        <th>Percentage</th>
                        <th>Last Class</th>
                        <th>Status</th>
                    </tr>
                </thead>

                <tbody>
                    {attendanceRecords.length > 0 ? (
                        attendanceRecords.map((record) => {
                            const percent = attendancePercent(record.attendedClasses, record.totalClasses);
                            const status = attendanceLevel(percent);
                            return (
                                <tr key={record.id}>
                                    <td>{studentLabel(record)}</td>
                                    <td>{record.studentName}</td>
                                    <td>{record.course}</td>
                                    <td>{record.totalClasses}</td>
                                    <td>{record.attendedClasses}</td>
                                    <td>{percent == null ? "—" : `${percent}%`}</td>
                                    <td>{formatDate(record.lastClassDate)}</td>
                                    <td>
                                        {status ? (
                                            <span className={`attendance-status ${status.toLowerCase()}`}>{status}</span>
                                        ) : "—"}
                                    </td>
                                </tr>
                            );
                        })
                    ) : (
                        <tr>
                            <td colSpan="8" style={{ textAlign: "center" }}>
                                No attendance records found.
                            </td>
                        </tr>
                    )}
                </tbody>
            </table>
        </div>
    );
}
