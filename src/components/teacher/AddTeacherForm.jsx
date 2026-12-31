import { useState } from "react";

const emptyForm = {
    id: "",
    name: "",
    email: "",
    password: "",
    department: "",
    qualification: "",
    experience: ""
};

const formFor = (t) => ({
    id: t.id,
    name: t.name ?? "",
    email: t.email ?? "",
    password: "",
    department: t.department ?? "",
    qualification: t.qualification ?? "",
    experience: t.experience ?? ""
});

export default function AddTeacherForm({
    addTeacher,
    editingTeacher,
    updateTeacher,
    onCancel
}) {
    // The page gives this form a new `key` for each teacher, so it starts from that teacher's values.
    const [teacher, setTeacher] = useState(() => (editingTeacher ? formFor(editingTeacher) : emptyForm));

    const handleSubmit = async (e) => {
        e.preventDefault();

        // The page reports success or failure; only clear the form when it worked.
        const ok = editingTeacher
            ? await updateTeacher(teacher)
            : await addTeacher(teacher);

        if (ok && !editingTeacher) setTeacher(emptyForm);
    };

    const set = (field) => (e) => setTeacher({ ...teacher, [field]: e.target.value });

    return (
        <div className="add-teacher-form">
            <h2>{editingTeacher ? "Edit Teacher" : "Add Teacher"}</h2>

            <form onSubmit={handleSubmit}>
                <label>Name</label>
                <input type="text" value={teacher.name} onChange={set("name")} required />

                <label>Email</label>
                <input type="email" value={teacher.email} onChange={set("email")} required />

                <label>{editingTeacher ? "New Password (leave blank to keep)" : "Password"}</label>
                <input type="password" placeholder="At least 6 characters" value={teacher.password}
                    onChange={set("password")} minLength={6}
                    required={!editingTeacher} autoComplete="new-password" />

                <label>Department</label>
                <input type="text" value={teacher.department} onChange={set("department")} />

                <label>Qualification</label>
                <input type="text" value={teacher.qualification} onChange={set("qualification")} />

                <label>Experience (Years)</label>
                <input type="number" min="0" value={teacher.experience} onChange={set("experience")} />

                <div className="form-actions">
                    <button type="submit" className="save-btn">
                        {editingTeacher ? "Update Teacher" : "Save Teacher"}
                    </button>
                    {editingTeacher && (
                        <button type="button" className="btn-filter" onClick={onCancel}>Cancel</button>
                    )}
                </div>
            </form>
        </div>
    );
}
