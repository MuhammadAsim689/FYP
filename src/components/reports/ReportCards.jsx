import { average, isAtRisk } from "../../utils/stats";

// Summary of exactly the students given, i.e. the filtered list.
export default function ReportCards({ students, filtering }) {
    const cgpa = average(students.map((s) => s.cgpa));
    const attendance = average(students.map((s) => s.attendance));

    return (
        <div className="report-cards">
            <div className="report-card">
                <h3>Students</h3>
                <h2>{students.length}</h2>
                <p>{filtering ? "Matching your filters" : "All students in this report"}</p>
            </div>

            <div className="report-card">
                <h3>Average CGPA</h3>
                <h2>{cgpa == null ? "—" : cgpa.toFixed(2)}</h2>
                <p>Previous CGPA, where recorded</p>
            </div>

            <div className="report-card">
                <h3>Average Attendance</h3>
                <h2>{attendance == null ? "—" : `${Math.round(attendance)}%`}</h2>
                <p>Overall attendance percentage</p>
            </div>

            <div className="report-card danger">
                <h3>At-Risk Students</h3>
                <h2>{students.filter(isAtRisk).length}</h2>
                <p>Flagged by the AI model</p>
            </div>
        </div>
    );
}
