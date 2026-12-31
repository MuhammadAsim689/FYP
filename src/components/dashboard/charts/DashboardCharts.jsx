import { Bar } from "react-chartjs-2";

import ChartCard from "./ChartCard";
import { COLORS, barOptions, barStyle, valueLabels } from "./chartTheme";
import {
    applicationStatuses, attendanceBands, cgpaBands, courseAverages, departmentRisk, riskSplit,
} from "../../../utils/chartData";

const SPLIT_CLASS = { "At Risk": "at-risk", "On Track": "on-track", "No data": "no-data" };

// A single series of columns or ranked bars, with each value written at the end of its bar.
function SimpleBars({ label, items, color = COLORS.blue, horizontal = false, max, height }) {
    return (
        <div className="chart-canvas" style={{ height }}>
            <Bar
                aria-label={`${label}: ${items.map((i) => `${i.label} ${i.value}`).join(", ")}`}
                role="img"
                data={{
                    labels: items.map((i) => i.label),
                    datasets: [{ label, data: items.map((i) => i.value), backgroundColor: color, ...barStyle }],
                }}
                options={barOptions({ horizontal, max })}
                plugins={[valueLabels]}
            />
        </div>
    );
}

// The whole student body as one bar split into its parts.
function RiskSplit({ parts, total }) {
    const share = (value) => (total ? Math.round((value / total) * 100) : 0);
    return (
        <div className="split">
            <div className="split-bar" role="img"
                aria-label={parts.map((p) => `${p.label}: ${p.value} students, ${share(p.value)}%`).join("; ")}>
                {parts.filter((p) => p.value > 0).map((p) => (
                    <div key={p.label} className={`split-part ${SPLIT_CLASS[p.label]}`} style={{ flexGrow: p.value }}
                        title={`${p.label}: ${p.value} students (${share(p.value)}%)`}>
                        {share(p.value) >= 8 && <span>{share(p.value)}%</span>}
                    </div>
                ))}
            </div>
            <ul className="split-legend">
                {parts.map((p) => (
                    <li key={p.label}>
                        <i className={SPLIT_CLASS[p.label]} aria-hidden="true" />
                        {p.label}: <strong>{p.value}</strong>
                    </li>
                ))}
            </ul>
        </div>
    );
}

// `marks` / `applications` are null when they could not be loaded.
export default function DashboardCharts({ students, marks, applications }) {
    const split = riskSplit(students);
    const departments = departmentRisk(students);
    const attendance = attendanceBands(students);
    const cgpa = cgpaBands(students);
    const courses = marks ? courseAverages(marks) : [];
    const statuses = applications ? applicationStatuses(applications) : [];
    const sum = (items) => items.reduce((n, i) => n + i.value, 0);

    return (
        <div className="dash-charts">
            <ChartCard title="AI Risk Overview" note={`${students.length} students`} wide
                empty={students.length === 0 && "No students yet."}
                columns={["Status", "Students"]} rows={split.map((p) => [p.label, p.value])}>
                <RiskSplit parts={split} total={students.length} />
            </ChartCard>

            <ChartCard title="Risk by Department" note="Number of students"
                empty={departments.length === 0 && "No students yet."}
                columns={["Department", "At Risk", "On Track or no data"]}
                rows={departments.map((d) => [d.department, d.atRisk, d.onTrack])}>
                <div className="chart-canvas" style={{ height: 90 + departments.length * 44 }}>
                    <Bar
                        role="img"
                        aria-label={departments.map((d) => `${d.department}: ${d.atRisk} of ${d.total} at risk`).join("; ")}
                        data={{
                            labels: departments.map((d) => d.department),
                            datasets: [
                                { label: "At Risk", data: departments.map((d) => d.atRisk), backgroundColor: COLORS.critical },
                                { label: "On Track or no data", data: departments.map((d) => d.onTrack), backgroundColor: COLORS.blue },
                            ].map((set) => ({
                                ...set, maxBarThickness: 24,
                                borderColor: COLORS.surface, borderWidth: { right: 2 }, // gap between the two parts
                            })),
                        }}
                        options={barOptions({ horizontal: true, stacked: true, legend: true })}
                    />
                </div>
            </ChartCard>

            <ChartCard title="Attendance" note="Students by overall attendance"
                empty={sum(attendance) === 0 && "No attendance recorded yet."}
                columns={["Attendance", "Students"]} rows={attendance.map((a) => [a.label, a.value])}>
                <SimpleBars label="Students" items={attendance} height={240}
                    color={[COLORS.critical, COLORS.warning, COLORS.good]} />
            </ChartCard>

            <ChartCard title="CGPA Distribution" note="Students by previous CGPA"
                empty={sum(cgpa) === 0 && "No CGPA recorded yet."}
                columns={["CGPA", "Students"]} rows={cgpa.map((c) => [c.label, c.value])}>
                <SimpleBars label="Students" items={cgpa} height={240} />
            </ChartCard>

            <ChartCard title="Internship Applications" note="By status"
                empty={!applications ? "Placements are unavailable." : sum(statuses) === 0 && "No applications yet."}
                columns={["Status", "Applications"]} rows={statuses.map((s) => [s.label, s.value])}>
                <SimpleBars label="Applications" items={statuses} height={240} />
            </ChartCard>

            <ChartCard title="Average Marks by Course" note="Out of 100, on assessments held so far" wide
                empty={!marks ? "Marks are unavailable." : courses.length === 0 && "No marks recorded yet."}
                columns={["Course", "Average"]} rows={courses.map((c) => [c.label, c.value])}>
                <SimpleBars label="Average mark" items={courses} horizontal max={100} height={30 + courses.length * 30} />
            </ChartCard>
        </div>
    );
}
