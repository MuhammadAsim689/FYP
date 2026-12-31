// Picks an icon (bootstrap-icons name) and a short heading for one piece of advice, so the next steps read as
// distinct cards instead of a bullet list. It only reads the advice text the server already produced.
// Order matters: the first match wins ("attend TA tutoring sessions" is coursework advice, not attendance).
const RULES = [
    [/quiz|assignment|assessment|concept|tutor|midterm|marks|paper/i, "journal-check", "Coursework"],
    [/attend|missing classes|classes/i, "calendar-check", "Attendance"],
    [/backlog|prerequisite/i, "layers", "Backlogs"],
    [/social|screen/i, "phone", "Screen time"],
    [/sleep/i, "moon-stars", "Sleep"],
    [/study|self-study/i, "book", "Study time"],
    [/lms|portal|login/i, "laptop", "Online activity"],
    [/\blabs?\b/i, "motherboard", "Lab work"],
    [/cgpa|advis|counsel|family|internet/i, "people", "Support"],
];

export function actionMeta(text, factor) {
    const source = `${factor || ""} ${text || ""}`;
    for (const [pattern, icon, title] of RULES) {
        if (pattern.test(source)) return { icon, title };
    }
    return { icon: "lightbulb", title: "Next step" };
}
