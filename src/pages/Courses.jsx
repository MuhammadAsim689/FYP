import { useCallback, useEffect, useState } from "react";

import Sidebar from "../components/Sidebar";
import Navbar from "../components/Navbar";

import CourseTable from "../components/course/CourseTable";
import AddCourseForm from "../components/course/AddCourseForm";
import TableSearch from "../components/common/TableSearch";
import { matchesSearch } from "../components/common/searchUtils";
import Modal from "../components/common/Modal";
import Pagination from "../components/common/Pagination";

import { coursesApi, teachersApi } from "../services/api";
import { getUserRole } from "../utils/auth";
import usePagination from "../utils/usePagination";

import "../styles/CourseManagement.css";

// Admins manage courses (students are mapped to them on the Enrollments page). A teacher sees only the
// courses assigned to them (the server filters the list), read-only.
export default function Courses() {
    const canManage = getUserRole() === "admin";

    const [courses, setCourses] = useState([]);
    const [teachers, setTeachers] = useState([]);
    const [query, setQuery] = useState("");
    const [editingCourse, setEditingCourse] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    const loadData = useCallback(
        () =>
            Promise.all([coursesApi.list(), canManage ? teachersApi.list() : Promise.resolve([])])
                .then(([c, t]) => {
                    setCourses(c);
                    setTeachers(t);
                })
                .catch((err) => setError(err.message))
                .finally(() => setLoading(false)),
        [canManage]
    );

    useEffect(() => {
        loadData();
    }, [loadData]);

    const addCourse = async (newCourse) => {
        try {
            await coursesApi.create({
                code: newCourse.code,
                name: newCourse.name,
                department: newCourse.department,
                semester: Number(newCourse.semester),
                creditHours: Number(newCourse.creditHours) || 3,
                hasLab: Boolean(newCourse.hasLab),
                teacherId: newCourse.teacherId ? Number(newCourse.teacherId) : null,
            });
            alert("Course Added Successfully! Add its students on the Enrollments page.");
            loadData();
            return true;
        } catch (err) {
            alert(err.message);
            return false;
        }
    };

    const deleteCourse = async (course) => {
        if (!window.confirm(
            `Delete ${course.code} ${course.name}?\n\nThis permanently deletes its ${course.studentCount} enrollment(s) ` +
            "and every mark, attendance record, prediction and feedback entry for this course. It cannot be undone."
        )) return;
        try {
            await coursesApi.remove(course.id);
            setCourses((prev) => prev.filter((c) => c.id !== course.id));
            if (editingCourse?.id === course.id) setEditingCourse(null);
        } catch (err) {
            alert(err.message);
        }
    };

    const updateCourse = async (updatedCourse) => {
        try {
            await coursesApi.update(updatedCourse.id, {
                code: updatedCourse.code,
                name: updatedCourse.name,
                department: updatedCourse.department,
                semester: Number(updatedCourse.semester),
                creditHours: Number(updatedCourse.creditHours) || 3,
                hasLab: Boolean(updatedCourse.hasLab),
                teacherId: updatedCourse.teacherId ? Number(updatedCourse.teacherId) : null,
            });
            alert("Course Updated Successfully!");
            setEditingCourse(null);
            loadData();
            return true;
        } catch (err) {
            alert(err.message);
            return false;
        }
    };

    const page = usePagination(
        courses.filter((c) => matchesSearch(c, query, ["code", "name", "teacher", "department"])),
        query
    );

    return (
        <div className="dashboard">
            <Sidebar />

            <div className="main-content">
                <Navbar />

                <div className="content">
                    <div className="page-header">
                        <h1>{canManage ? "Course Management" : "My Courses"}</h1>
                        <p>
                            {canManage
                                ? "Manage all university courses. Assign students to them on the Enrollments page."
                                : "Courses assigned to you."}
                        </p>
                    </div>

                    {loading ? (
                        <p className="loading-text">Loading courses...</p>
                    ) : error ? (
                        <p className="loading-text">{error}</p>
                    ) : (
                        <>
                            <div className="card">
                                <TableSearch
                                    value={query}
                                    onChange={setQuery}
                                    placeholder="Find courses by code, name, teacher or department"
                                />
                                <CourseTable
                                    courses={page.rows}
                                    deleteCourse={deleteCourse}
                                    editCourse={setEditingCourse}
                                    readOnly={!canManage}
                                />
                                <Pagination view={page} />
                            </div>

                            {canManage && (
                                <div className="card">
                                    <AddCourseForm teachers={teachers} addCourse={addCourse} />
                                </div>
                            )}

                            {editingCourse && (
                                <Modal label={`Edit ${editingCourse.code}`} onClose={() => setEditingCourse(null)}>
                                    <AddCourseForm
                                        key={editingCourse.id}
                                        teachers={teachers}
                                        editingCourse={editingCourse}
                                        updateCourse={updateCourse}
                                        onCancel={() => setEditingCourse(null)}
                                    />
                                </Modal>
                            )}
                        </>
                    )}
                </div>
            </div>
        </div>
    );
}
