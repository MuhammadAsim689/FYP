import { useEffect, useState } from "react";

import Sidebar from "../components/Sidebar";
import Navbar from "../components/Navbar";

import ReportCards from "../components/reports/ReportCards";
import StudentReportTable from "../components/reports/StudentReportTable";
import Pagination from "../components/common/Pagination";
import TableSearch from "../components/common/TableSearch";
import { matchesSearch } from "../components/common/searchUtils";

import { studentsApi, coursesApi, enrollmentsApi, reportsApi } from "../services/api";
import { getUserRole } from "../utils/auth";
import usePagination from "../utils/usePagination";

import "../styles/Reports.css";

const NO_FILTERS = { query: "", department: "", semester: "", course: "", status: "" };
const SEARCH_FIELDS = ["name", "studentCode", "email"];

// The one full list of students with their performance. Teachers get only their own roster and courses
// (scoped by the server). The summary cards, the table and the Excel file all follow the filters.
export default function Reports() {
    const role = getUserRole();

    const [students, setStudents] = useState([]);
    const [courses, setCourses] = useState([]);
    const [enrollments, setEnrollments] = useState([]);
    const [filters, setFilters] = useState(NO_FILTERS);
    const [downloading, setDownloading] = useState(false);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    useEffect(() => {
        Promise.all([studentsApi.list("?includeRisk=true"), coursesApi.list(), enrollmentsApi.list()])
            .then(([s, c, e]) => {
                setStudents(s);
                setCourses(c);
                setEnrollments(e);
            })
            .catch((err) => setError(err.message))
            .finally(() => setLoading(false));
    }, []);

    const setFilter = (name, value) => setFilters((prev) => ({ ...prev, [name]: value }));

    const enrolledIn = (courseId) =>
        new Set(enrollments.filter((e) => String(e.courseId) === courseId).map((e) => e.studentId));
    const inCourse = filters.course ? enrolledIn(filters.course) : null;

    const visible = students.filter(
        (s) =>
            matchesSearch(s, filters.query, SEARCH_FIELDS) &&
            (!filters.department || s.department === filters.department) &&
            (!filters.semester || String(s.semester) === filters.semester) &&
            (!filters.status || (s.riskStatus ?? "No data") === filters.status) &&
            (!inCourse || inCourse.has(s.id))
    );
    const page = usePagination(visible, Object.values(filters).join("|"));

    const departments = [...new Set(students.map((s) => s.department).filter(Boolean))].sort();
    const semesters = [...new Set(students.map((s) => s.semester).filter((v) => v != null))].sort((a, b) => a - b);
    const filtering = Object.values(filters).some(Boolean);

    const downloadExcel = async () => {
        setDownloading(true);
        try {
            await reportsApi.exportStudents(visible.map((s) => s.id), `student_report_${new Date().toLocaleDateString("en-CA")}.xlsx`);
        } catch (err) {
            alert(err.message);
        } finally {
            setDownloading(false);
        }
    };

    return (
        <div className="dashboard">
            <Sidebar />

            <div className="main-content">
                <Navbar />

                <div className="content">
                    <div className="page-header">
                        <h1>Reports</h1>
                        <p>Student performance reports. Filter the list, then download it as Excel.</p>
                    </div>

                    {loading ? (
                        <p className="loading-text">Loading reports...</p>
                    ) : error ? (
                        <p className="loading-text">{error}</p>
                    ) : (
                        <>
                            <div className="card">
                                <div className="report-filters">
                                    <TableSearch
                                        value={filters.query}
                                        onChange={(value) => setFilter("query", value)}
                                        placeholder="Find students by name, ID or email"
                                    />
                                    {role === "admin" && (
                                        <select value={filters.department} onChange={(e) => setFilter("department", e.target.value)} aria-label="Department">
                                            <option value="">All departments</option>
                                            {departments.map((d) => <option key={d} value={d}>{d}</option>)}
                                        </select>
                                    )}
                                    <select value={filters.semester} onChange={(e) => setFilter("semester", e.target.value)} aria-label="Semester">
                                        <option value="">All semesters</option>
                                        {semesters.map((n) => <option key={n} value={String(n)}>Semester {n}</option>)}
                                    </select>
                                    <select value={filters.course} onChange={(e) => setFilter("course", e.target.value)} aria-label="Course">
                                        <option value="">All courses</option>
                                        {courses.map((c) => <option key={c.id} value={String(c.id)}>{c.code} — {c.name}</option>)}
                                    </select>
                                    <select value={filters.status} onChange={(e) => setFilter("status", e.target.value)} aria-label="AI status">
                                        <option value="">All AI statuses</option>
                                        <option value="At Risk">At Risk</option>
                                        <option value="On Track">On Track</option>
                                        <option value="No data">No data</option>
                                    </select>
                                    {filtering && (
                                        <button className="btn-filter" onClick={() => setFilters(NO_FILTERS)}>Clear filters</button>
                                    )}
                                    <button className="btn-primary" onClick={downloadExcel} disabled={downloading || visible.length === 0}>
                                        {downloading ? "Preparing..." : <><i className="bi bi-download" aria-hidden="true" /> Download Excel</>}
                                    </button>
                                </div>
                                <p className="report-count">Showing {visible.length} of {students.length} students</p>
                            </div>

                            <ReportCards students={visible} filtering={filtering} />

                            <div className="card">
                                <StudentReportTable students={page.rows} />
                                <Pagination view={page} />
                            </div>
                        </>
                    )}
                </div>
            </div>
        </div>
    );
}
