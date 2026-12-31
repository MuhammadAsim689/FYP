import StudentOverview from "../components/dashboard/StudentOverview";

export default function StudentDashboard() {
    return (
        <StudentOverview
            heading="Student Dashboard"
            description="Track your attendance, marks and AI risk prediction for this semester."
            loadingText="Loading your dashboard..."
        />
    );
}
