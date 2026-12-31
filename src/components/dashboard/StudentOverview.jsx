import { useEffect, useState } from "react";

import StudentShell from "../student-dashboard/StudentShell";
import { IdentityCard, KpiGrid } from "../student-dashboard/SummaryCards";
import { CgpaChart, MarksChart } from "../student-dashboard/Charts";
import RiskAnalysis from "../student-dashboard/RiskAnalysis";
import { MyCourses, Notifications, QuickActions } from "../student-dashboard/BottomRow";
import {
    cgpaHistory, courseRows, notifications, recommendedActions, reportCsv, riskFactors, summary,
} from "../student-dashboard/dashboardData";

import { studentsApi, attendanceApi, marksApi, predictApi, coursesApi, alertsApi, placementsApi } from "../../services/api";
import { studentLabel } from "../../utils/stats";
import { saveTextFile } from "../../utils/saveFile";

// The student dashboard. Everything comes from the API; the risk prediction is produced by the model the admin made
// active. Details live on My Attendance, My Marks and My Prediction.
export default function StudentOverview({ heading, description, loadingText }) {
    const [data, setData] = useState(null);
    const [prediction, setPrediction] = useState(null);
    const [predictionFailed, setPredictionFailed] = useState(false);
    const [alerts, setAlerts] = useState(null);
    const [placements, setPlacements] = useState(null);
    const [feedFailed, setFeedFailed] = useState(false);
    const [error, setError] = useState("");

    useEffect(() => {
        studentsApi
            .me()
            .then((student) =>
                Promise.all([
                    attendanceApi.list(`?studentId=${student.id}`),
                    marksApi.list(`?studentId=${student.id}`),
                    coursesApi.list(), // the server returns only the courses this student is enrolled in
                ]).then(([attendance, marks, courses]) => setData({ student, attendance, marks, courses })))
            .catch((err) => setError(err.message));

        // Loaded on their own: if one of these is unavailable, the rest of the dashboard still works.
        predictApi
            .run({})
            .then(setPrediction)
            .catch(() => setPredictionFailed(true));
        alertsApi
            .current()
            .then(setAlerts)
            .catch(() => {
                setAlerts({ count: 0, alerts: [] });
                setFeedFailed(true);
            });
        Promise.all([placementsApi.opportunities(), placementsApi.myApplications()])
            .then(([opportunities, applications]) => setPlacements({ opportunities, applications }))
            .catch(() => {
                setPlacements({ opportunities: [], applications: [] });
                setFeedFailed(true);
            });
    }, []);

    const shell = (children) => (
        <StudentShell title={heading} description={description} student={data?.student} alertCount={alerts?.count}>
            {children}
        </StudentShell>
    );

    if (error) return shell(<p className="text-sm text-slate-500">{error}</p>);
    if (!data) return shell(<p className="text-sm text-slate-500">{loadingText}</p>);

    const { student, attendance, marks, courses } = data;
    const rows = courseRows(courses, attendance, marks, prediction);
    const totals = summary(rows, attendance, marks);
    const history = cgpaHistory(student);

    const ranked = [...rows].sort((a, b) => (b.risk ?? -1) - (a.risk ?? -1));
    const topCourse = rows.find((r) => r.id === prediction?.course_id) ?? ranked[0];
    const factors = topCourse ? riskFactors(student, topCourse) : [];
    const actions = recommendedActions(student, ranked, prediction?.status);

    const downloadReport = () =>
        saveTextFile(
            `performance_report_${studentLabel(student)}.csv`,
            reportCsv({ student, studentId: studentLabel(student), totals, rows, prediction, factors, actions }),
            "text/csv",
        );

    return shell(
        <>
            <IdentityCard student={student} />

            <KpiGrid
                student={student}
                history={history}
                totals={totals}
                prediction={prediction}
                predictionFailed={predictionFailed}
            />

            <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
                <div className="flex min-w-0 flex-col gap-5 lg:col-span-8">
                    <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
                        <MarksChart rows={rows} />
                        <CgpaChart history={history} />
                    </div>
                    <MyCourses rows={rows} />
                </div>
                <RiskAnalysis
                    prediction={prediction}
                    failed={predictionFailed}
                    course={topCourse}
                    factors={factors}
                    actions={actions}
                />
            </div>

            <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
                <QuickActions onDownload={downloadReport} />
                <Notifications
                    items={notifications({ alerts, rows, ...placements })}
                    loading={!alerts || !placements}
                    failed={feedFailed}
                />
            </div>
        </>
    );
}
