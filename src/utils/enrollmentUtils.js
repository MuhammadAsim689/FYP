const sameText = (a, b) => (a ?? "").trim().toLowerCase() === (b ?? "").trim().toLowerCase();

// Is the student in the course's own department and semester (its usual intake)?
export const inIntake = (student, course) =>
    Boolean(course) && sameText(student.department, course.department) && student.semester === course.semester;

// The same students, the course's usual intake first. Nobody is left out.
export const intakeFirst = (students, course) =>
    [...students].sort((a, b) => Number(inIntake(b, course)) - Number(inIntake(a, course)));
