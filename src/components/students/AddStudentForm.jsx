import { useId, useState } from "react";

import CourseDropdown from "./CourseDropdown";

// Admins record only the basics. Study / sleep / social-media habits are answered by the
// student themselves in their behavioural profile, so they are deliberately not part of this form.
const emptyForm = {
    id: "",
    name: "",
    email: "",
    studentCode: "",
    department: "",
    semester: "",
    cgpa: ""
};

const formFor = (s) => ({
    id: s.id,
    name: s.name ?? "",
    email: s.email ?? "",
    studentCode: s.studentCode ?? "",
    department: s.department ?? "",
    semester: s.semester ?? "",
    cgpa: s.cgpa ?? ""
});

const sameText = (a, b) => (a ?? "").trim().toLowerCase() === (b ?? "").trim().toLowerCase();

// Add form on the Students page, and the edit form inside its pop-up (`editingStudent` + the ids of the courses
// they take now, `enrolledIds`). The page gives it a `key`, so it starts from that student's values.
export default function AddStudentForm({
    addStudent,
    editingStudent,
    updateStudent,
    onCancel,
    courses = [],
    enrolledIds = []
}) {
    const id = useId();
    const [student, setStudent] = useState(() => (editingStudent ? formFor(editingStudent) : emptyForm));
    // null = use the default (new student: this department + semester; existing: what they take now)
    const [picked, setPicked] = useState(null);
    const [saving, setSaving] = useState(false);

    const suggested = student.department.trim() && student.semester
        ? courses.filter((c) => sameText(c.department, student.department) && Number(c.semester) === Number(student.semester))
            .map((c) => c.id)
        : [];
    const selected = picked ?? (editingStudent ? enrolledIds : suggested);
    const departments = [...new Set(courses.map((c) => c.department).filter(Boolean))];

    const handleSubmit = async (e) => {
        e.preventDefault();
        setSaving(true);
        const values = { ...student, courseIds: selected };

        // The page reports success or failure; only clear the form when it worked.
        const ok = editingStudent ? await updateStudent(values) : await addStudent(values);
        setSaving(false);

        if (ok && !editingStudent) {
            setStudent(emptyForm);
            setPicked(null);
        }
    };

    const set = (field) => (e) => setStudent({ ...student, [field]: e.target.value });

    // For a new student, changing the department or semester goes back to the default course selection.
    const setCourseDriver = (field) => (e) => {
        setStudent({ ...student, [field]: e.target.value });
        if (!editingStudent) setPicked(null);
    };

    return (
        <div className="add-student-form">
            <h2>{editingStudent ? "Edit Student" : "Add Student"}</h2>

            <form onSubmit={handleSubmit}>
                <label>Student Name</label>
                <input type="text" placeholder="Enter student name" value={student.name}
                    onChange={set("name")} required />

                <label>Email</label>
                <input type="email" placeholder="Enter email" value={student.email}
                    onChange={set("email")} required />

                <label>Student ID</label>
                <input type="text" placeholder="e.g. FA25-BCS-001" value={student.studentCode}
                    onChange={set("studentCode")} maxLength={30} required />

                <label>Department</label>
                <input type="text" placeholder="Computer Science" value={student.department}
                    list={`${id}-departments`} onChange={setCourseDriver("department")} required />
                <datalist id={`${id}-departments`}>
                    {departments.map((d) => <option key={d} value={d} />)}
                </datalist>

                <label>Semester</label>
                <input type="number" min="1" max="12" placeholder="Enter semester"
                    value={student.semester} onChange={setCourseDriver("semester")} required />

                <label>{editingStudent ? "CGPA" : "Initial CGPA"}</label>
                {/* a student added by bulk upload may have no CGPA yet: editing must still be possible */}
                <input type="number" step="0.01" min="0" max="4" placeholder="0.00 - 4.00"
                    value={student.cgpa} onChange={set("cgpa")} required={!editingStudent} />

                <label htmlFor={`${id}-courses`}>Course enrollment</label>
                <CourseDropdown id={`${id}-courses`} courses={courses} selected={selected} onChange={setPicked}
                    suggestedIds={suggested} />

                <div className="form-actions">
                    <button type="submit" className="save-btn" disabled={saving}>
                        {saving ? "Saving..." : editingStudent ? "Update Student" : "Save Student"}
                    </button>
                    {editingStudent && (
                        <button type="button" className="btn-filter" onClick={onCancel}>Cancel</button>
                    )}
                </div>
            </form>
        </div>
    );
}
