import { useEffect, useRef, useState } from "react";

import PredictionResult from "./PredictionResult";
import SimulationResult from "./SimulationResult";
import WhatIfSimulator from "./WhatIfSimulator";

import { predictApi, studentsApi } from "../../services/api";
import { withMinimumDelay } from "../../utils/delay";

// The student's prediction page: pick a subject from the dropdown to see the prediction for it, then use the
// what-if simulator to see which changes would move that prediction. Everything is read-only for the student;
// nothing they simulate is saved.
export default function StudentPrediction() {
    const [studentId, setStudentId] = useState(null);
    const [courses, setCourses] = useState([]);
    const [courseId, setCourseId] = useState("");          // "" = all subjects (highest risk)
    const [features, setFeatures] = useState(null);        // recorded values for the chosen subject
    const [result, setResult] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [sim, setSim] = useState(null);
    const [simBusy, setSimBusy] = useState(false);
    const [simError, setSimError] = useState("");
    const latest = useRef(0);                              // ignores answers to a subject the student already left
    const latestSim = useRef(0);                           // only the newest comparison is shown

    const clearSim = () => {
        latestSim.current += 1;
        setSim(null);
        setSimBusy(false);
        setSimError("");
    };

    const show = (sid, cid) => {
        const ticket = ++latest.current;
        setLoading(true);
        setError("");
        latestSim.current += 1; // a comparison still on its way belongs to the old subject
        setSim(null);
        setSimBusy(false);
        setSimError("");
        setCourseId(cid ? String(cid) : "");

        const prediction = withMinimumDelay(predictApi.run(cid ? { courseId: Number(cid) } : {}));
        const recorded = cid ? studentsApi.features(sid, cid) : Promise.resolve(null);

        Promise.all([prediction, recorded])
            .then(([r, f]) => {
                if (ticket !== latest.current) return;
                setResult(r);
                setFeatures(f?.features ?? null);
            })
            .catch((err) => ticket === latest.current && setError(err.message))
            .finally(() => ticket === latest.current && setLoading(false));
    };

    // First visit: find the student's subjects and show the first one.
    useEffect(() => {
        studentsApi
            .me()
            .then(async (me) => {
                setStudentId(me.id);
                const data = await studentsApi.features(me.id);
                setCourses(data.courses);
                show(me.id, data.courseId);
            })
            .catch((err) => {
                setError(err.message);
                setLoading(false);
            });
    }, []);

    const simulate = async (changes) => {
        if (!courseId) return;
        const ticket = ++latestSim.current;
        setSimBusy(true);
        setSimError("");
        try {
            const answer = await predictApi.whatIf({ courseId: Number(courseId), ...changes });
            if (ticket === latestSim.current) setSim(answer);
        } catch (err) {
            if (ticket !== latestSim.current) return;
            setSim(null);
            setSimError(err.message);
        } finally {
            if (ticket === latestSim.current) setSimBusy(false);
        }
    };

    return (
        <div className="prediction-layout">
            <div>
            <div className="prediction-card">
                <h2>Your subjects</h2>

                <div className="subject-picker">
                <label htmlFor="student-subject">Show the prediction for</label>
                <select
                    id="student-subject"
                    value={courseId}
                    disabled={loading || studentId == null}
                    onChange={(e) => show(studentId, e.target.value)}
                >
                    <option value="">All subjects (highest risk)</option>
                    {courses.map((c) => (
                        <option key={c.id} value={c.id}>{c.name}</option>
                    ))}
                </select>
                </div>

                {error && <p className="prediction-error" role="alert">{error}</p>}

                {courseId && features ? (
                    <WhatIfSimulator
                        key={courseId}
                        features={features}
                        sim={sim}
                        busy={simBusy}
                        error={simError}
                        onRun={simulate}
                        onReset={clearSim}
                    />
                ) : (
                    !loading && (
                        <p className="prediction-hint">
                            Choose a subject to try the what-if simulator and see which changes would lower your risk.
                        </p>
                    )
                )}
            </div>

                {/* the full side-by-side comparison, directly under the numbers that produced it */}
                <SimulationResult sim={sim} />
            </div>

            <div>
                <PredictionResult result={result} loading={loading} />
            </div>
        </div>
    );
}
