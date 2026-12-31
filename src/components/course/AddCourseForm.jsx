import { useState } from "react";

const emptyForm = {
    id: "",
    code: "",
    name: "",
    teacherId: "",
    department: "",
    semester: "",
    creditHours: "",
    hasLab: false
};

const formFor = (c) => ({
    id: c.id,
    code: c.code,
    name: c.name,
    teacherId: c.teacherId || "",
    department: c.department ?? "",
    semester: c.semester ?? "",
    creditHours: c.creditHours,
    hasLab: Boolean(c.hasLab)
});

export default function AddCourseForm({
    teachers,
    addCourse,
    editingCourse,
    updateCourse,
    onCancel
}) {
    // The page gives this form a new `key` for each course, so it starts from that course's values.
    const [course, setCourse] = useState(() => (editingCourse ? formFor(editingCourse) : emptyForm));

    const handleSubmit = async (e) => {
        e.preventDefault();

        // The page reports success or failure; only clear the form when it worked.
        const ok = editingCourse
            ? await updateCourse(course)
            : await addCourse(course);

        if (ok && !editingCourse) setCourse(emptyForm);
    };

    return (
        <div className="add-course-form">
            <h2>
                {editingCourse ? "Edit Course" : "Add Course"}
            </h2>

            <form onSubmit={handleSubmit}>
                <label>Course Code</label>
                <input
                    type="text"
                    placeholder="CSC412"
                    value={course.code}
                    onChange={(e) => setCourse({ ...course, code: e.target.value })}
                    required
                />

                <label>Course Name</label>
                <input
                    type="text"
                    placeholder="Visual Programming"
                    value={course.name}
                    onChange={(e) => setCourse({ ...course, name: e.target.value })}
                    required
                />

                <label>Teacher</label>
                <select
                    value={course.teacherId}
                    onChange={(e) => setCourse({ ...course, teacherId: e.target.value })}
                >
                    <option value="">Unassigned</option>
                    {teachers.map((t) => (
                        <option key={t.id} value={t.id}>{t.name}</option>
                    ))}
                </select>

                <label>Department</label>
                <input
                    type="text"
                    placeholder="Computer Science"
                    value={course.department}
                    onChange={(e) => setCourse({ ...course, department: e.target.value })}
                    required
                />

                <label>Semester</label>
                <input
                    type="number"
                    value={course.semester}
                    onChange={(e) => setCourse({ ...course, semester: e.target.value })}
                    required
                />

                <label>Credit Hours</label>
                <input
                    type="number"
                    value={course.creditHours}
                    onChange={(e) => setCourse({ ...course, creditHours: e.target.value })}
                    required
                />

                <label>
                    <input
                        type="checkbox"
                        checked={course.hasLab}
                        onChange={(e) => setCourse({ ...course, hasLab: e.target.checked })}
                        style={{ width: "auto", marginRight: "8px" }}
                    />
                    This course has a lab component
                </label>

                <div className="form-actions">
                    <button type="submit" className="save-btn">
                        {editingCourse ? "Update Course" : "Save Course"}
                    </button>
                    {editingCourse && (
                        <button type="button" className="btn-filter" onClick={onCancel}>Cancel</button>
                    )}
                </div>
            </form>
        </div>
    );
}
