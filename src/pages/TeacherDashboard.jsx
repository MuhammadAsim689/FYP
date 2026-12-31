import { useEffect, useState } from "react";

import Sidebar from "../components/Sidebar";
import Navbar from "../components/Navbar";
import StatCard from "../components/dashboard/StatCard";
import RiskBadge from "../components/prediction/RiskBadge";
import StudentInspector from "../components/teacher/StudentInspector";

import { teachersApi, studentsApi, coursesApi } from "../services/api";
import {
    LOW_ATTENDANCE, isAtRisk, isLowAttendance, needingAttention, studentLabel,
} from "../utils/stats";

const TOP_STUDENTS = 10;

// Every list on this page is scoped by the server to the teacher's own courses:
// courses they teach and the students enrolled in them.
// The dashboard summarises and links; attendance, marks and predictions are done on their own pages.
export default function TeacherDashboard() {
    const [teacher, setTeacher] = useState(null);
    const [roster, setRoster] = useState([]);
    const [courses, setCourses] = useState([]);
    const [inspected, setInspected] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    useEffect(() => {
        Promise.all([teachersApi.me(), studentsApi.roster(), coursesApi.list()])
            .then(([me, students, myCourses]) => {
                setTeacher(me);
                setRoster(students);
                setCourses(myCourses);
            })
            .catch((err) => setError(err.message))
            .finally(() => setLoading(false));
    }, []);

    if (loading) {
        return <DashboardShell><p className="loading-text">Loading your dashboard...</p></DashboardShell>;
    }

    if (error || !teacher) {
        return (
            <DashboardShell>
                <p className="loading-text">
                    {error || "No teacher profile is linked to this account yet."}
                </p>
            </DashboardShell>
        );
    }

    const atRiskCount = roster.filter(isAtRisk).length;
    const lowAttendanceCount = roster.filter(isLowAttendance).length;
    const attention = needingAttention(roster);

    return (
        <DashboardShell>
            <div className="page-header">
                <h1>Teacher Dashboard</h1>
                <p>Your courses at a glance, and the students who may need support.</p>
            </div>

            <div className="teacher-dashboard-grid">
                <div className="teacher-profile-card">
                    <h2>{teacher.name}</h2>
                    <p>{teacher.department} Department</p>

                    <div className="teacher-info-list">
                        <div>
                            <span>Email</span>
                            <strong>{teacher.email || "—"}</strong>
                        </div>
                        <div>
                            <span>Qualification</span>
                            <strong>{teacher.qualification || "—"}</strong>
                        </div>
                        <div>
                            <span>Experience</span>
                            <strong>{teacher.experience ?? 0} Years</strong>
                        </div>
                    </div>
                </div>

                <div className="stat-grid two-columns">
                    <StatCard label="My Students" value={roster.length} note="Enrolled in your courses" to="/students" />
                    <StatCard label="My Courses" value={courses.length} note="Assigned to you" to="/courses" />
                    <StatCard label="Low Attendance" value={lowAttendanceCount} tone="warning"
                        note={`Students below ${LOW_ATTENDANCE}% overall`} to="/attendance" />
                    <StatCard label="At-Risk Students" value={atRiskCount} tone="danger"
                        note="View alerts and next steps" to="/alerts" />
                </div>
            </div>

            <div className="card">
                <div className="table-header">
                    <h2>Students Needing Attention</h2>
                </div>

                {attention.length > 0 ? (
                    <table>
                        <thead>
                            <tr>
                                <th>Student ID</th>
                                <th>Student Name</th>
                                <th>My Courses</th>
                                <th>Attendance</th>
                                <th>AI Risk</th>
                                <th></th>
                            </tr>
                        </thead>
                        <tbody>
                            {attention.slice(0, TOP_STUDENTS).map((student) => (
                                <tr key={student.id}>
                                    <td>{studentLabel(student)}</td>
                                    <td>{student.name}</td>
                                    <td>{student.courses.map((c) => c.name).join(", ")}</td>
                                    <td className={isLowAttendance(student) ? "low-value" : ""}>
                                        {student.attendance != null ? `${student.attendance}%` : "—"}
                                    </td>
                                    <td>
                                        <RiskBadge
                                            status={student.riskStatus}
                                            probability={student.riskProbability}
                                            compact
                                        />
                                    </td>
                                    <td>
                                        <button className="edit-btn" onClick={() => setInspected(student)}>
                                            Inspect
                                        </button>
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                ) : (
                    <p className="empty-note">
                        {roster.length === 0
                            ? "No students are enrolled in your courses yet."
                            : `Nobody is At Risk or below ${LOW_ATTENDANCE}% attendance.`}
                    </p>
                )}
            </div>

            {inspected && <StudentInspector student={inspected} onClose={() => setInspected(null)} />}
        </DashboardShell>
    );
}

function DashboardShell({ children }) {
    return (
        <div className="dashboard">
            <Sidebar />
            <div className="main-content">
                <Navbar />
                <div className="content">{children}</div>
            </div>
        </div>
    );
}
