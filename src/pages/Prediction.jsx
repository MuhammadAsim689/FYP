import { useEffect, useRef, useState } from "react";

import Sidebar from "../components/Sidebar";
import Navbar from "../components/Navbar";

import PredictionForm from "../components/prediction/PredictionForm";
import PredictionResult from "../components/prediction/PredictionResult";
import StudentPrediction from "../components/prediction/StudentPrediction";
import BatchPrediction from "../components/prediction/BatchPrediction";

import { predictApi, studentsApi } from "../services/api";
import { getUserRole } from "../utils/auth";
import { withMinimumDelay } from "../utils/delay";

import "../styles/Prediction.css";

// Every prediction on this page is produced by the model the admin has made active on the server.
// Admins and teachers pick a student + course; students see their own subjects and get the what-if simulator.
export default function Prediction() {
    const role = getUserRole();
    const isStaff = role === "admin" || role === "teacher";

    return (
        <div className="dashboard">
            <Sidebar />

            <div className="main-content">
                <Navbar />

                <div className="content">
                    <div className="page-header">
                        <h1>AI Performance Prediction</h1>
                        <p>
                            {isStaff
                                ? role === "admin"
                                    ? "Predict for one student, one semester or the whole university with the active AI model."
                                    : "Predict for one student or for all your students at once with the active AI model."
                                : "Your early-warning risk for each subject, and what could change it."}
                        </p>
                    </div>

                    {isStaff ? <StaffPrediction role={role} /> : <StudentPrediction />}
                </div>
            </div>
        </div>
    );
}

// ---------- Admin and teachers: one student, or many students at once ----------
function StaffPrediction({ role }) {
    const [mode, setMode] = useState("single");

    return (
        <>
            <div className="prediction-tabs" role="tablist">
                <button role="tab" aria-selected={mode === "single"} className={mode === "single" ? "active" : ""} onClick={() => setMode("single")}>
                    Single student
                </button>
                <button role="tab" aria-selected={mode === "many"} className={mode === "many" ? "active" : ""} onClick={() => setMode("many")}>
                    {role === "admin" ? "Semester-wise / all students" : "All my students"}
                </button>
            </div>

            {mode === "single" ? <SingleStudentPrediction role={role} /> : <BatchPrediction role={role} />}
        </>
    );
}

// Pick a student (teachers: their roster only) and a course
function SingleStudentPrediction({ role }) {
    // Teachers' predictions are always stored: that is what their feedback attaches to.
    const saveLocked = role === "teacher";

    const [students, setStudents] = useState([]);
    const [studentId, setStudentId] = useState("");
    const [courses, setCourses] = useState([]);
    const [courseId, setCourseId] = useState("");
    const [save, setSave] = useState(false);
    const [result, setResult] = useState(null);
    const [history, setHistory] = useState([]);
    const [error, setError] = useState("");
    const [busy, setBusy] = useState(false);
    const running = useRef(false); // blocks a second submit while one is in flight

    useEffect(() => {
        studentsApi
            .list() // the server already limits a teacher to enrolled students
            .then(setStudents)
            .catch((err) => setError(err.message));
    }, []);

    const loadCourses = (sid) =>
        studentsApi
            .features(sid)
            .then((data) => {
                setCourses(data.courses);
                setCourseId(data.courseId ? String(data.courseId) : "");
                setError("");
            })
            .catch((err) => setError(err.message));

    const loadHistory = (sid) =>
        predictApi
            .history(`?studentId=${sid}&limit=5`)
            .then(setHistory)
            .catch(() => setHistory([]));

    const handleStudentChange = (sid) => {
        setStudentId(sid);
        setResult(null);
        setHistory([]);
        setSave(false);
        setCourses([]);
        setCourseId("");
        if (!sid) return;
        loadCourses(sid);
        loadHistory(sid);
    };

    const handleCourseChange = (cid) => {
        setCourseId(cid);
        setResult(null);
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        if (running.current || !studentId || !courseId) return;
        running.current = true;
        setError("");
        setResult(null);
        setBusy(true);

        try {
            const body = { studentId: Number(studentId), courseId: Number(courseId), save: save || saveLocked };
            setResult(await withMinimumDelay(predictApi.run(body)));
            if (save || saveLocked) loadHistory(studentId);
        } catch (err) {
            setError(err.message);
        } finally {
            running.current = false;
            setBusy(false);
        }
    };

    return (
        <div className="prediction-layout">
            <PredictionForm
                students={students}
                courses={courses}
                studentId={studentId}
                courseId={courseId}
                save={save}
                saveLocked={saveLocked}
                busy={busy}
                error={error}
                onStudentChange={handleStudentChange}
                onCourseChange={handleCourseChange}
                onSaveChange={setSave}
                onSubmit={handleSubmit}
            />

            <PredictionResult result={result} history={history} loading={busy} canGiveFeedback={role === "teacher"} />
        </div>
    );
}
