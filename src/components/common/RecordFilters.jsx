import TableSearch from "./TableSearch";

// Search box + course filter for the attendance and marks tables. Extra filters go in as children.
export default function RecordFilters({ query, onQuery, courseId, onCourse, courses, children }) {
    return (
        <div className="record-filters">
            <TableSearch value={query} onChange={onQuery} placeholder="Find by student name, ID or course" />
            <select value={courseId} onChange={(e) => onCourse(e.target.value)} aria-label="Course">
                <option value="">All courses</option>
                {courses.map((c) => (
                    <option key={c.id} value={String(c.id)}>{c.name}</option>
                ))}
            </select>
            {children}
        </div>
    );
}
