// The model inputs a teacher/admin can inspect and override on the Prediction page.
// `key` is the feature name the backend expects. Marks are percentages (0-100).
export const PREDICTION_FIELDS = [
    { key: "attendance_percentage", label: "Attendance (%)", min: 0, max: 100, step: "0.1" },
    { key: "assignment_average", label: "Assignment average (%)", min: 0, max: 100, step: "0.1" },
    { key: "quiz_average", label: "Quiz average (%)", min: 0, max: 100, step: "0.1" },
    { key: "midterm_marks", label: "Midterm marks (%)", min: 0, max: 100, step: "0.1" },
    { key: "lab_assignment_average", label: "Lab assignment average (%)", min: 0, max: 100, step: "0.1" },
    { key: "lab_mid_average", label: "Lab mid marks (%)", min: 0, max: 100, step: "0.1" },
    { key: "previous_cgpa", label: "Previous CGPA (0-4)", min: 0, max: 4, step: "0.01" },
    { key: "previous_backlogs", label: "Previous backlogs", min: 0, max: 30, step: "1" },
    { key: "study_hours_per_day", label: "Study hours per day", min: 0, max: 24, step: "0.1" },
];
