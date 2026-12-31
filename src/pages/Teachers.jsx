import { useCallback, useEffect, useState } from "react";

import Sidebar from "../components/Sidebar";
import Navbar from "../components/Navbar";

import TeacherTable from "../components/teacher/TeacherTable";
import TableSearch from "../components/common/TableSearch";
import { matchesSearch } from "../components/common/searchUtils";
import AddTeacherForm from "../components/teacher/AddTeacherForm";
import Modal from "../components/common/Modal";
import Pagination from "../components/common/Pagination";

import { teachersApi } from "../services/api";
import usePagination from "../utils/usePagination";

import "../styles/TeacherManagement.css";

export default function Teachers() {
    const [teachers, setTeachers] = useState([]);
    const [editingTeacher, setEditingTeacher] = useState(null);
    const [query, setQuery] = useState("");
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    const loadTeachers = useCallback(
        () =>
            teachersApi
                .list()
                .then(setTeachers)
                .catch((err) => setError(err.message))
                .finally(() => setLoading(false)),
        []
    );

    useEffect(() => {
        loadTeachers();
    }, [loadTeachers]);

    const addTeacher = async (newTeacher) => {
        try {
            await teachersApi.create({
                name: newTeacher.name,
                email: newTeacher.email,
                password: newTeacher.password,
                department: newTeacher.department,
                qualification: newTeacher.qualification,
                experience: Number(newTeacher.experience) || 0,
            });
            alert("Teacher Added Successfully!");
            loadTeachers();
            return true;
        } catch (err) {
            alert(err.message);
            return false;
        }
    };

    const deleteTeacher = async (teacher) => {
        const courses = teacher.courses
            ? ` Their ${teacher.courses} course(s) will be left without a teacher.`
            : "";
        if (!window.confirm(
            `Delete ${teacher.name}?${courses} Their prediction feedback and alerts are deleted too.`)) return;
        try {
            await teachersApi.remove(teacher.id);
            setTeachers((prev) => prev.filter((t) => t.id !== teacher.id));
            if (editingTeacher?.id === teacher.id) setEditingTeacher(null);
        } catch (err) {
            alert(err.message);
        }
    };

    const updateTeacher = async (updatedTeacher) => {
        try {
            await teachersApi.update(updatedTeacher.id, {
                name: updatedTeacher.name,
                email: updatedTeacher.email,
                department: updatedTeacher.department,
                qualification: updatedTeacher.qualification,
                experience: Number(updatedTeacher.experience) || 0,
                ...(updatedTeacher.password ? { password: updatedTeacher.password } : {}),
            });
            alert("Teacher Updated Successfully!");
            setEditingTeacher(null);
            loadTeachers();
            return true;
        } catch (err) {
            alert(err.message);
            return false;
        }
    };

    const page = usePagination(
        teachers.filter((t) => matchesSearch(t, query, ["name", "email", "department", "qualification"])),
        query
    );

    return (
        <div className="dashboard">
            <Sidebar />

            <div className="main-content">
                <Navbar />

                <div className="content">
                    <div className="page-header">
                        <h1>Teacher Management</h1>
                        <p>Manage all registered teachers.</p>
                    </div>

                    {loading ? (
                        <p className="loading-text">Loading teachers...</p>
                    ) : error ? (
                        <p className="loading-text">{error}</p>
                    ) : (
                        <>
                            <TableSearch
                                value={query}
                                onChange={setQuery}
                                placeholder="Find teachers by name, email or department"
                            />
                            <TeacherTable
                                teachers={page.rows}
                                deleteTeacher={deleteTeacher}
                                editTeacher={setEditingTeacher}
                            />
                            <Pagination view={page} />

                            <div>
                                <AddTeacherForm addTeacher={addTeacher} />
                            </div>

                            {editingTeacher && (
                                <Modal label={`Edit ${editingTeacher.name}`} onClose={() => setEditingTeacher(null)}>
                                    <AddTeacherForm
                                        key={editingTeacher.id}
                                        editingTeacher={editingTeacher}
                                        updateTeacher={updateTeacher}
                                        onCancel={() => setEditingTeacher(null)}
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
