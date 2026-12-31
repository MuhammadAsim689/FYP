// What a student can try changing in the what-if simulator: the things they can actually influence.
// `key` is the model feature name the backend expects. Marks are percentages (0-100); habit limits mirror
// the behavioural survey. CGPA and backlogs are history and cannot be changed, so they are not offered.
// step "any": the inputs start at the recorded values, which have decimals (30.65, 1.8 hours). A coarser step
// makes the browser reject those untouched values and silently block the Simulate button.
export const WHAT_IF_GROUPS = [
    {
        title: "Academic work in this subject",
        fields: [
            { key: "attendance_percentage", label: "Attendance (%)", min: 0, max: 100, step: "any" },
            { key: "quiz_average", label: "Quiz average (%)", min: 0, max: 100, step: "any" },
            { key: "assignment_average", label: "Assignment average (%)", min: 0, max: 100, step: "any" },
            { key: "midterm_marks", label: "Midterm marks (%)", min: 0, max: 100, step: "any" },
            { key: "lab_assignment_average", label: "Lab assignment average (%)", min: 0, max: 100, step: "any", lab: true },
            { key: "lab_mid_average", label: "Lab mid marks (%)", min: 0, max: 100, step: "any", lab: true },
        ],
    },
    {
        title: "Daily habits",
        fields: [
            { key: "study_hours_per_day", label: "Study hours per day", min: 0, max: 8, step: "any" },
            { key: "sleep_hours", label: "Sleep hours per night", min: 3, max: 12, step: "any" },
            { key: "social_media_hours", label: "Social media hours per day", min: 0, max: 12, step: "any" },
            { key: "lms_logins_per_week", label: "LMS logins per week", min: 0, max: 500, step: "any" },
        ],
    },
];
