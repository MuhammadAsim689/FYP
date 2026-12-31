import { Suspense, lazy, useEffect, useState } from "react";
import { Link } from "react-router-dom";

import Sidebar from "../components/Sidebar";
import Navbar from "../components/Navbar";
import StatCard from "../components/dashboard/StatCard";
import RiskBadge from "../components/prediction/RiskBadge";

import { studentsApi, teachersApi, coursesApi, marksApi, placementsApi } from "../services/api";
import { average, mostAtRisk, studentLabel } from "../utils/stats";

const TOP_STUDENTS = 8;

// The charting library is only downloaded when an admin opens the dashboard.
const DashboardCharts = lazy(() => import("../components/dashboard/charts/DashboardCharts"));

// The admin overview: summarises and links. The full lists live on their own pages.
export default function AdminDashboard() {
    const [data, setData] = useState(null);
    const [error, setError] = useState("");

    useEffect(() => {
        Promise.all([
            studentsApi.list("?includeRisk=true"),
            teachersApi.list(),
            coursesApi.list(),
            marksApi.list().catch(() => null),         // these two only feed graphs and one card:
            placementsApi.received().catch(() => null), // a failure never hides the rest of the dashboard
        ])
            .then(([students, teachers, courses, marks, applications]) =>
                setData({ students, teachers, courses, marks, applications }))
            .catch((err) => setError(err.message));
    }, []);

    return (
        <div className="dashboard">
            <Sidebar />

            <div className="main-content">
                <Navbar />

                <div className="content">
                    {error ? (
                        <p className="loading-text">{error}</p>
                    ) : !data ? (
                        <p className="loading-text">Loading dashboard...</p>
                    ) : (
                        <Overview {...data} />
                    )}
                </div>
            </div>
        </div>
    );
}

function Overview({ students, teachers, courses, marks, applications }) {
    const cgpa = average(students.map((s) => s.cgpa));
    const attendance = average(students.map((s) => s.attendance));
    const atRisk = mostAtRisk(students);
    const unassigned = courses.filter((c) => !c.teacherId).length;
    const waiting = applications ? applications.filter((a) => a.status === "pending").length : null;

    return (
        <>
            <div className="analytics-header">
                <div>
                    <h1>Analytics Dashboard</h1>
                    <p>AI-powered overview of academic performance.</p>
                </div>

                <Link className="btn-primary" to="/reports">Open Reports</Link>
            </div>

            <div className="stat-grid">
                <StatCard label="Total Students" value={students.length} note="Registered students" to="/students" />
                <StatCard label="Teachers" value={teachers.length} note="Registered faculty" to="/teachers" />
                <StatCard label="Courses" value={courses.length} to="/courses"
                    tone={unassigned ? "warning" : ""}
                    note={unassigned ? `${unassigned} without a teacher` : "All have a teacher"} />
                <StatCard label="Average CGPA" value={cgpa == null ? "—" : cgpa.toFixed(2)}
                    note="Previous CGPA, where recorded" />
                <StatCard label="Average Attendance" value={attendance == null ? "—" : `${Math.round(attendance)}%`}
                    note="Across students with attendance" to="/attendance" />
                <StatCard label="At-Risk Students" value={atRisk.length} tone="danger"
                    note="Flagged by the AI model" to="/reports" />
                <StatCard label="Applications Waiting" value={waiting ?? "—"} to="/admin/placements"
                    tone={waiting ? "warning" : ""}
                    note={waiting == null ? "Placements unavailable" : "Internship applications to review"} />
            </div>

            <Suspense fallback={<p className="loading-text">Loading graphs...</p>}>
                <DashboardCharts students={students} marks={marks} applications={applications} />
            </Suspense>

            <div className="card">
                <div className="table-header">
                    <h2>Highest-Risk Students</h2>
                </div>

                {atRisk.length > 0 ? (
                    <table>
                        <thead>
                            <tr>
                                <th>Student ID</th>
                                <th>Name</th>
                                <th>Department</th>
                                <th>Semester</th>
                                <th>Attendance</th>
                                <th>AI Risk</th>
                            </tr>
                        </thead>
                        <tbody>
                            {atRisk.slice(0, TOP_STUDENTS).map((s) => (
                                <tr key={s.id}>
                                    <td>{studentLabel(s)}</td>
                                    <td>{s.name}</td>
                                    <td>{s.department ?? "—"}</td>
                                    <td>{s.semester ?? "—"}</td>
                                    <td>{s.attendance != null ? `${s.attendance}%` : "—"}</td>
                                    <td>
                                        <RiskBadge status={s.riskStatus} probability={s.riskProbability} compact />
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                ) : (
                    <p className="empty-note">No students are At Risk.</p>
                )}
            </div>
        </>
    );
}
