import { useEffect, useState } from "react";

import Sidebar from "../components/Sidebar";
import Navbar from "../components/Navbar";
import BehavioralSurveyForm from "../components/survey/BehavioralSurveyForm";
import { surveyFromStudent } from "../components/survey/surveyUtils";

import { studentsApi } from "../services/api";

// The student's own behavioural profile: the self-reported inputs the model uses. It can be filled in once
// and edited later. Marks and attendance are not here - those stay with teachers.
export default function StudentProfile() {
    const [student, setStudent] = useState(null);
    const [error, setError] = useState("");

    useEffect(() => {
        studentsApi
            .me()
            .then(setStudent)
            .catch((err) => setError(err.message));
    }, []);

    return (
        <div className="dashboard">
            <Sidebar />

            <div className="main-content">
                <Navbar />

                <div className="content">
                    <div className="page-header">
                        <h1>Behavioral Profile</h1>
                        <p>Your study habits and routine, used by the AI together with your academic records.</p>
                    </div>

                    {error ? (
                        <p className="loading-text">{error}</p>
                    ) : !student ? (
                        <p className="loading-text">Loading your profile...</p>
                    ) : (
                        <div className="card" style={{ maxWidth: "620px" }}>
                            <span className={`profile-status ${student.hasCompletedBehavioralSurvey ? "done" : "todo"}`}>
                                {student.hasCompletedBehavioralSurvey ? "Profile completed" : "Not completed yet"}
                            </span>

                            <BehavioralSurveyForm
                                initial={surveyFromStudent(student)}
                                submitLabel={student.hasCompletedBehavioralSurvey ? "Update profile" : "Save profile"}
                                onSaved={setStudent}
                            />

                            <p className="models-note">
                                Attendance and marks are recorded by your teachers and cannot be changed here.
                            </p>
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}
