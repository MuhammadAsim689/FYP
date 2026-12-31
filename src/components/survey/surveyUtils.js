// Limits mirror the backend (SurveyBody): study 0-8, sleep 3-12, social media 0-12,
// and study + sleep + social media must fit inside 20 hours of the day.
export const MAX_DAILY_HOURS = 20;

export const DEFAULT_SURVEY = {
    studyHoursPerDay: 3,
    sleepHours: 7,
    socialMediaHours: 2,
    internetAccess: "Average",
    familySupport: "Medium",
    parentEducation: "Bachelor",
    lmsLoginsPerWeek: 5,
};

// Builds the form state from a student record (/api/students/me), falling back to defaults.
export function surveyFromStudent(student) {
    return {
        studyHoursPerDay: student?.studyHours ?? DEFAULT_SURVEY.studyHoursPerDay,
        sleepHours: student?.sleepHours ?? DEFAULT_SURVEY.sleepHours,
        socialMediaHours: student?.socialMediaHours ?? DEFAULT_SURVEY.socialMediaHours,
        internetAccess: student?.internetAccess ?? DEFAULT_SURVEY.internetAccess,
        familySupport: student?.familySupport ?? DEFAULT_SURVEY.familySupport,
        parentEducation: student?.parentEducation ?? DEFAULT_SURVEY.parentEducation,
        lmsLoginsPerWeek: student?.lmsLoginsPerWeek ?? DEFAULT_SURVEY.lmsLoginsPerWeek,
    };
}
