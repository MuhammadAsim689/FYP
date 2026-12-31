import { useState } from "react";

import ImportPanel from "./ImportPanel";
import { importsApi } from "../../services/api";

// Teacher: marks and attendance for a whole course from an Excel / CSV file.
export default function CourseImport({ courses, onImported }) {
    const [courseId, setCourseId] = useState(courses[0]?.id ?? "");
    const course = courses.find((c) => String(c.id) === String(courseId));

    if (courses.length === 0) {
        return <p className="loading-text">No courses are assigned to you yet.</p>;
    }

    return (
        <div className="course-import">
            <div className="table-header"><h2>Upload Marks and Attendance from Excel</h2></div>
            <p className="import-note">
                Download the course&apos;s template (it already holds what is saved), fill it in and choose the file.
                Blank cells change nothing.
            </p>

            <p className="bulk-step">Course</p>
            <select className="bulk-select" value={courseId} onChange={(e) => setCourseId(e.target.value)}
                aria-label="Course to upload">
                {courses.map((c) => (
                    <option key={c.id} value={c.id}>{c.code} — {c.name}</option>
                ))}
            </select>

            {/* a new course starts a new upload */}
            <ImportPanel
                key={courseId}
                downloadTemplate={() =>
                    importsApi.courseTemplate(courseId, `${course?.code ?? "course"}_marks_attendance.xlsx`)}
                upload={(file, commit) => importsApi.course(courseId, file, commit)}
                onImported={onImported}
            />
        </div>
    );
}
