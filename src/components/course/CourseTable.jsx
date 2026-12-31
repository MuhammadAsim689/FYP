export default function CourseTable({
    courses,
    deleteCourse,
    editCourse,
    readOnly = false
}) {
    return (
        <div className="courses-table">
            <div className="table-header">
                <h2>Courses</h2>
            </div>

            <table>
                <thead>
                    <tr>
                        <th>Course Code</th>
                        <th>Course Name</th>
                        <th>Teacher</th>
                        <th>Department</th>
                        <th>Semester</th>
                        <th>Credit Hours</th>
                        <th>Lab</th>
                        <th>Students</th>
                        {!readOnly && <th>Actions</th>}
                    </tr>
                </thead>

                <tbody>
                    {courses.length > 0 ? (
                        courses.map((course) => (
                            <tr key={course.id}>
                                <td>{course.code}</td>
                                <td>{course.name}</td>
                                <td>{course.teacher}</td>
                                <td>{course.department}</td>
                                <td>{course.semester}</td>
                                <td>{course.creditHours}</td>
                                <td>{course.hasLab ? "Yes" : "No"}</td>
                                <td>{course.studentCount}</td>

                                {!readOnly && (
                                    <td>
                                        <div className="row-actions">
                                            <button className="edit-btn" onClick={() => editCourse(course)}>
                                                Edit
                                            </button>
                                            <button className="delete-btn" onClick={() => deleteCourse(course)}>
                                                Delete
                                            </button>
                                        </div>
                                    </td>
                                )}
                            </tr>
                        ))
                    ) : (
                        <tr>
                            <td colSpan={readOnly ? "8" : "9"} style={{ textAlign: "center" }}>
                                No Courses Found
                            </td>
                        </tr>
                    )}
                </tbody>
            </table>
        </div>
    );
}
