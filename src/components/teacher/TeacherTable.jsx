export default function TeacherTable({
    teachers,
    deleteTeacher,
    editTeacher
}) {

    return (

        <div className="teachers-table">

            <div className="table-header">

                <h2>Teachers</h2>

            </div>

            <table>

                <thead>

                    <tr>

                        <th>ID</th>
                        <th>Name</th>
                        <th>Email</th>
                        <th>Department</th>
                        <th>Qualification</th>
                        <th>Experience</th>
                        <th>Courses</th>
                        <th>Actions</th>

                    </tr>

                </thead>

                <tbody>

                    {teachers.length > 0 ? (

                        teachers.map((teacher) => (

                            <tr key={teacher.id}>

                                <td>{teacher.id}</td>
                                <td>{teacher.name}</td>
                                <td>{teacher.email}</td>
                                <td>{teacher.department}</td>
                                <td>{teacher.qualification}</td>
                                <td>{teacher.experience} Years</td>
                                <td>{teacher.courses}</td>

                                <td>
                                    <div className="row-actions">
                                        <button className="edit-btn" onClick={() => editTeacher(teacher)}>
                                            Edit
                                        </button>
                                        <button className="delete-btn" onClick={() => deleteTeacher(teacher)}>
                                            Delete
                                        </button>
                                    </div>
                                </td>

                            </tr>

                        ))

                    ) : (

                        <tr>

                            <td colSpan="8" style={{ textAlign: "center" }}>
                                No teachers found.
                            </td>

                        </tr>

                    )}

                </tbody>

            </table>

        </div>

    );

}