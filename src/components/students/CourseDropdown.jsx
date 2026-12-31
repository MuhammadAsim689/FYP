import { useEffect, useRef, useState } from "react";

import { matchesSearch } from "../common/searchUtils";

// A drop-down list of courses with a checkbox on each. `suggestedIds` (the courses of the student's department
// and semester) are listed first.
export default function CourseDropdown({ id, courses, selected, onChange, suggestedIds = [] }) {
    const [open, setOpen] = useState(false);
    const [query, setQuery] = useState("");
    const root = useRef(null);

    useEffect(() => {
        if (!open) return undefined;
        const outside = (e) => !root.current.contains(e.target) && setOpen(false);
        // While the list is open, Escape closes the list only - not the pop-up around it. Listening in the
        // capture phase gets there first, wherever the keyboard focus is.
        const escape = (e) => {
            if (e.key !== "Escape") return;
            e.stopPropagation();
            setOpen(false);
        };
        document.addEventListener("mousedown", outside);
        window.addEventListener("keydown", escape, true);
        return () => {
            document.removeEventListener("mousedown", outside);
            window.removeEventListener("keydown", escape, true);
        };
    }, [open]);

    const toggle = (courseId) =>
        onChange(selected.includes(courseId) ? selected.filter((x) => x !== courseId) : [...selected, courseId]);

    // Enter in the search box must not save the form.
    const onKeyDown = (e) => {
        if (e.key === "Enter" && e.target.type === "search") e.preventDefault();
    };

    const found = courses.filter((c) => matchesSearch(c, query, ["code", "name", "department"]));
    const groups = [
        ["This department and semester", found.filter((c) => suggestedIds.includes(c.id))],
        [suggestedIds.length ? "Other courses" : "All courses", found.filter((c) => !suggestedIds.includes(c.id))],
    ].filter(([, list]) => list.length > 0);
    const chosen = courses.filter((c) => selected.includes(c.id));

    return (
        <div className="course-dropdown" ref={root} onKeyDown={onKeyDown}>
            <button type="button" id={id} className="course-dropdown-toggle" aria-expanded={open}
                onClick={() => setOpen(!open)}>
                <span>{chosen.length ? `${chosen.length} course(s) selected` : "Select courses"}</span>
                <span aria-hidden="true">{open ? "▲" : "▼"}</span>
            </button>

            {open && (
                <div className="course-dropdown-panel">
                    <input type="search" value={query} onChange={(e) => setQuery(e.target.value)}
                        placeholder="Search by code, name or department" aria-label="Search courses" />
                    <div className="course-dropdown-list" role="group" aria-label="Courses">
                        {groups.map(([title, list]) => (
                            <div key={title}>
                                <h4>{title}</h4>
                                {list.map((c) => (
                                    <label key={c.id}>
                                        <input type="checkbox" checked={selected.includes(c.id)}
                                            onChange={() => toggle(c.id)} />
                                        <span>
                                            {c.code} · {c.name}
                                            <small className={c.teacherId ? "" : "warn"}>
                                                {c.department ?? "—"}, semester {c.semester ?? "—"} -{" "}
                                                {c.teacherId ? c.teacher : "no teacher assigned"}
                                            </small>
                                        </span>
                                    </label>
                                ))}
                            </div>
                        ))}
                        {groups.length === 0 && (
                            <p>{courses.length ? "No course matches your search." : "No courses exist yet."}</p>
                        )}
                    </div>
                </div>
            )}

            {chosen.length > 0 && (
                <ul className="course-chips">
                    {chosen.map((c) => (
                        <li key={c.id}>
                            {c.code}
                            <button type="button" onClick={() => toggle(c.id)} aria-label={`Remove ${c.code}`}>✕</button>
                        </li>
                    ))}
                </ul>
            )}
        </div>
    );
}
