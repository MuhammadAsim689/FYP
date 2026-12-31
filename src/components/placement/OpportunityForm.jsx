import { useId, useState } from "react";

import { WORK_MODES } from "./placementUtils";

const EMPTY = {
    title: "",
    company: "",
    description: "",
    location: "",
    workMode: "onsite",
    duration: "",
    stipend: "",
    deadline: "",
    isOpen: true,
    minCgpa: "",
    maxBacklogs: "",
    minSemester: "",
    departments: [],
};

// An existing opportunity -> form values (inputs want "" rather than null).
const toForm = (opportunity) =>
    Object.fromEntries(Object.keys(EMPTY).map((key) => [key, opportunity[key] ?? EMPTY[key]]));

const optionalNumber = (value) => (value === "" ? null : Number(value));

// Add / edit form (admin). The parent gives it a `key`, so switching what is edited resets it.
export default function OpportunityForm({ editing, departments, onSave, onCancel }) {
    const [form, setForm] = useState(() => (editing ? toForm(editing) : EMPTY));
    const [saving, setSaving] = useState(false);
    const uid = useId(); // the add form and the edit pop-up can be on the page together

    const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

    const toggleDepartment = (name) =>
        setForm({
            ...form,
            departments: form.departments.includes(name)
                ? form.departments.filter((d) => d !== name)
                : [...form.departments, name],
        });

    // Keep a saved department selectable even if no student or course carries it any more.
    const choices = [...new Set([...departments, ...(editing?.departments ?? [])])];

    const handleSubmit = async (e) => {
        e.preventDefault();
        setSaving(true);
        const ok = await onSave({
            ...form,
            minCgpa: optionalNumber(form.minCgpa),
            maxBacklogs: optionalNumber(form.maxBacklogs),
            minSemester: optionalNumber(form.minSemester),
        });
        setSaving(false);
        if (ok && !editing) setForm(EMPTY);
    };

    return (
        <div>
            <h2 className="placement-heading">{editing ? "Edit Internship" : "Add Internship"}</h2>

            <form className="placement-form" onSubmit={handleSubmit}>
                <div>
                    <label htmlFor={`${uid}-title`}>Title</label>
                    <input id={`${uid}-title`} value={form.title} onChange={set("title")} maxLength={150}
                        placeholder="Software Engineering Intern" required />
                </div>
                <div>
                    <label htmlFor={`${uid}-company`}>Company</label>
                    <input id={`${uid}-company`} value={form.company} onChange={set("company")} maxLength={150} required />
                </div>

                <div className="placement-wide">
                    <label htmlFor={`${uid}-description`}>Description</label>
                    <textarea id={`${uid}-description`} value={form.description} onChange={set("description")} rows={5}
                        maxLength={4000} placeholder="Role, responsibilities and required skills" required />
                </div>

                <div>
                    <label htmlFor={`${uid}-location`}>Location</label>
                    <input id={`${uid}-location`} value={form.location} onChange={set("location")} maxLength={120} />
                </div>
                <div>
                    <label htmlFor={`${uid}-mode`}>Work Mode</label>
                    <select id={`${uid}-mode`} value={form.workMode} onChange={set("workMode")}>
                        {Object.entries(WORK_MODES).map(([value, label]) => (
                            <option key={value} value={value}>{label}</option>
                        ))}
                    </select>
                </div>
                <div>
                    <label htmlFor={`${uid}-duration`}>Duration</label>
                    <input id={`${uid}-duration`} value={form.duration} onChange={set("duration")} maxLength={60}
                        placeholder="8 weeks" />
                </div>
                <div>
                    <label htmlFor={`${uid}-stipend`}>Stipend</label>
                    <input id={`${uid}-stipend`} value={form.stipend} onChange={set("stipend")} maxLength={60}
                        placeholder="PKR 25,000 / month" />
                </div>
                <div>
                    <label htmlFor={`${uid}-deadline`}>Apply By</label>
                    <input id={`${uid}-deadline`} type="date" value={form.deadline} onChange={set("deadline")}
                        min={editing ? undefined : new Date().toLocaleDateString("en-CA")} required />
                </div>
                <div>
                    <label htmlFor={`${uid}-open`}>Applications</label>
                    <select id={`${uid}-open`} value={form.isOpen ? "open" : "closed"}
                        onChange={(e) => setForm({ ...form, isOpen: e.target.value === "open" })}>
                        <option value="open">Open</option>
                        <option value="closed">Closed (hidden from new applicants)</option>
                    </select>
                </div>

                <div className="placement-wide">
                    <h3 className="placement-subheading">Eligibility</h3>
                    <p className="explain-note">Leave a field empty if it should not restrict anyone.</p>
                </div>

                <div>
                    <label htmlFor={`${uid}-cgpa`}>Minimum CGPA</label>
                    <input id={`${uid}-cgpa`} type="number" min="0" max="4" step="0.01" value={form.minCgpa}
                        onChange={set("minCgpa")} />
                </div>
                <div>
                    <label htmlFor={`${uid}-backlogs`}>Maximum Backlogs</label>
                    <input id={`${uid}-backlogs`} type="number" min="0" max="30" step="1" value={form.maxBacklogs}
                        onChange={set("maxBacklogs")} />
                </div>
                <div>
                    <label htmlFor={`${uid}-semester`}>Minimum Semester</label>
                    <input id={`${uid}-semester`} type="number" min="1" max="12" step="1" value={form.minSemester}
                        onChange={set("minSemester")} />
                </div>

                <div className="placement-wide">
                    <span className="placement-label">Departments (none ticked = all departments)</span>
                    <div className="course-picker">
                        {choices.length > 0 ? (
                            choices.map((name) => (
                                <label key={name}>
                                    <input type="checkbox" checked={form.departments.includes(name)}
                                        onChange={() => toggleDepartment(name)} />
                                    {name}
                                </label>
                            ))
                        ) : (
                            <small>No departments are recorded yet.</small>
                        )}
                    </div>
                </div>

                <div className="placement-wide placement-actions">
                    <button type="submit" className="save-btn" disabled={saving}>
                        {saving ? "Saving..." : editing ? "Update Internship" : "Save Internship"}
                    </button>
                    {editing && (
                        <button type="button" className="btn-filter" onClick={onCancel}>Cancel</button>
                    )}
                </div>
            </form>
        </div>
    );
}
