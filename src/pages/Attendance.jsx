import { useCallback, useEffect, useState } from "react";

import Sidebar from "../components/Sidebar";
import Navbar from "../components/Navbar";

import AttendanceTable from "../components/attendance/AttendanceTable";
import ClassAttendanceChecklist from "../components/attendance/ClassAttendanceChecklist";
import Pagination from "../components/common/Pagination";
import RecordFilters from "../components/common/RecordFilters";
import { matchesSearch } from "../components/common/searchUtils";

import { attendanceApi, studentsApi, coursesApi } from "../services/api";
import { getUserRole } from "../utils/auth";
import {
    GOOD_ATTENDANCE, LOW_ATTENDANCE, attendanceLevel, attendancePercent, countStudents, courseOptions,
} from "../utils/stats";
import usePagination from "../utils/usePagination";

import "../styles/Attendance.css";

const SEARCH_FIELDS = ["studentName", "studentCode", "course"];
const levelOf = (r) => attendanceLevel(attendancePercent(r.attendedClasses, r.totalClasses));

export default function Attendance() {
    const role = getUserRole();
    const isTeacher = role === "teacher";
    const isStaff = isTeacher || role === "admin";

    const [attendanceRecords, setAttendanceRecords] = useState([]);
    const [courses, setCourses] = useState([]);
    const [query, setQuery] = useState("");
    const [courseId, setCourseId] = useState("");
    const [level, setLevel] = useState("");
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    const loadData = useCallback(() => {
        let request;
        if (isTeacher) {
            request = Promise.all([attendanceApi.list(), coursesApi.list()]).then(([records, courseList]) => {
                setAttendanceRecords(records);
                setCourses(courseList);
            });
        } else if (isStaff) {
            request = attendanceApi.list().then(setAttendanceRecords);
        } else {
            request = studentsApi
                .me()
                .then((me) => attendanceApi.list(`?studentId=${me.id}`))
                .then(setAttendanceRecords);
        }
        return request.catch((err) => setError(err.message)).finally(() => setLoading(false));
    }, [isTeacher, isStaff]);

    useEffect(() => {
        loadData();
    }, [loadData]);

    // The summary cards and the table always describe the same filtered records.
    const matching = attendanceRecords.filter(
        (r) => (!courseId || String(r.courseId) === courseId) && matchesSearch(r, query, SEARCH_FIELDS)
    );
    const count = (name) => matching.filter((r) => levelOf(r) === name).length;
    const shown = level ? matching.filter((r) => levelOf(r) === level) : matching;
    const page = usePagination(shown, `${query}|${courseId}|${level}`);

    return (
        <div className="dashboard">
            <Sidebar />

            <div className="main-content">
                <Navbar />

                <div className="content">
                    <div className="page-header">
                        <h1>Attendance {isTeacher ? "Management" : "Overview"}</h1>
                        <p>
                            {isTeacher
                                ? "Mark who was present in each class, then review every student's attendance below."
                                : role === "admin"
                                    ? "Read-only overview of all attendance. Teachers record attendance for their own courses."
                                    : "Your attendance in each subject."}
                        </p>
                    </div>

                    {loading ? (
                        <p className="loading-text">Loading attendance...</p>
                    ) : error ? (
                        <p className="loading-text">{error}</p>
                    ) : (
                        <>
                            {isTeacher && (
                                <div className="card">
                                    <ClassAttendanceChecklist courses={courses} onSaved={loadData} />
                                </div>
                            )}

                            <div className="attendance-summary">
                                <div className="attendance-summary-card">
                                    <h3>Course Records</h3>
                                    <h2>{matching.length}</h2>
                                    <p>{isStaff ? `${countStudents(matching)} student(s)` : "One per subject"}</p>
                                </div>

                                <div className="attendance-summary-card">
                                    <h3>Good Attendance</h3>
                                    <h2>{count("Good")}</h2>
                                    <p>Records at {GOOD_ATTENDANCE}% or above</p>
                                </div>

                                <div className="attendance-summary-card">
                                    <h3>Warning</h3>
                                    <h2>{count("Warning")}</h2>
                                    <p>Records from {LOW_ATTENDANCE}% to {GOOD_ATTENDANCE - 1}%</p>
                                </div>

                                <div className="attendance-summary-card danger">
                                    <h3>Short Attendance</h3>
                                    <h2>{count("Short")}</h2>
                                    <p>Records below {LOW_ATTENDANCE}%</p>
                                </div>
                            </div>

                            <div className="card">
                                {isStaff && (
                                    <RecordFilters query={query} onQuery={setQuery} courseId={courseId}
                                        onCourse={setCourseId} courses={courseOptions(attendanceRecords)}>
                                        <select value={level} onChange={(e) => setLevel(e.target.value)}
                                            aria-label="Attendance status">
                                            <option value="">All statuses</option>
                                            <option value="Good">Good</option>
                                            <option value="Warning">Warning</option>
                                            <option value="Short">Short</option>
                                        </select>
                                    </RecordFilters>
                                )}
                                <AttendanceTable attendanceRecords={page.rows} />
                                <Pagination view={page} />
                            </div>
                        </>
                    )}
                </div>
            </div>
        </div>
    );
}
