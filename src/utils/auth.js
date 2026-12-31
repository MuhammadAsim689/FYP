export const ROLE_LABELS = {
    admin: "Administrator",
    student: "Student",
    teacher: "Teacher",
};

export const DASHBOARD_PATHS = {
    admin: "/admin",
    student: "/student",
    teacher: "/teacher",
};

export const SIDEBAR_TITLES = {
    admin: "Admin Panel",
    student: "Student Portal",
    teacher: "Teacher Portal",
};

export const ROLE_MENUS = {
    admin: [
        { path: "/admin", icon: "speedometer2", label: "Admin Dashboard" },
        { path: "/students", icon: "people", label: "Students" },
        { path: "/teachers", icon: "person-workspace", label: "Teachers" },
        { path: "/courses", icon: "book", label: "Courses" },
        { path: "/admin/enrollments", icon: "diagram-3", label: "Enrollments" },
        { path: "/prediction", icon: "cpu", label: "AI Prediction" },
        { path: "/attendance", icon: "calendar-check", label: "Attendance" },
        { path: "/marks", icon: "award", label: "Marks" },
        { path: "/reports", icon: "file-earmark-bar-graph", label: "Reports" },
        { path: "/admin/models", icon: "graph-up-arrow", label: "Model Evaluation" },
        { path: "/admin/feedback", icon: "chat-square-text", label: "Model Feedback" },
        { path: "/admin/placements", icon: "briefcase", label: "Placements" },
        { path: "/settings", icon: "gear", label: "Settings" },
    ],
    teacher: [
        { path: "/teacher", icon: "speedometer2", label: "Teacher Dashboard" },
        { path: "/students", icon: "people", label: "My Students" },
        { path: "/courses", icon: "book", label: "My Courses" },
        { path: "/attendance", icon: "calendar-check", label: "Student Attendance" },
        { path: "/marks", icon: "award", label: "Student Marks" },
        { path: "/prediction", icon: "cpu", label: "AI Prediction" },
        { path: "/reports", icon: "file-earmark-bar-graph", label: "Class Reports" },
        { path: "/alerts", icon: "bell", label: "Alerts" },
        { path: "/settings", icon: "gear", label: "Settings" },
    ],
    student: [
        { path: "/student", icon: "speedometer2", label: "Student Dashboard" },
        { path: "/attendance", icon: "calendar-check", label: "My Attendance" },
        { path: "/marks", icon: "award", label: "My Marks" },
        { path: "/prediction", icon: "cpu", label: "My Prediction" },
        { path: "/student/placements", icon: "briefcase", label: "Placements" },
        { path: "/alerts", icon: "bell", label: "Alerts" },
        { path: "/profile", icon: "clipboard2-pulse", label: "Behavioral Profile" },
        { path: "/settings", icon: "gear", label: "Settings" },
    ],
};

const ROUTE_ACCESS = {
    "/admin": ["admin"],
    "/teacher": ["teacher"],
    "/student": ["student"],
    "/students": ["admin", "teacher"],
    "/teachers": ["admin"],
    "/courses": ["admin", "teacher"],
    "/admin/enrollments": ["admin"],
    "/admin/models": ["admin"],
    "/admin/feedback": ["admin"],
    "/admin/placements": ["admin"],
    "/student/placements": ["student"],
    "/profile": ["student"],
    "/settings": ["admin", "teacher", "student"],
    "/alerts": ["teacher", "student"],
    "/prediction": ["admin", "teacher", "student"],
    "/attendance": ["admin", "teacher", "student"],
    "/marks": ["admin", "teacher", "student"],
    "/reports": ["admin", "teacher"],
};

export function normalizeRole(role) {
    const normalized = (role || "").toLowerCase();
    return DASHBOARD_PATHS[normalized] ? normalized : "student";
}

export function getLoggedInUser() {
    try {
        const stored = localStorage.getItem("loggedInUser");
        if (!stored) return null;

        const user = JSON.parse(stored);
        return {
            ...user,
            role: normalizeRole(user.role),
        };
    } catch {
        return null;
    }
}

export function getAuthToken() {
    return localStorage.getItem("authToken");
}

// Called after a successful /api/auth/login response: { token, user }
export function setLoggedInUser(token, user) {
    localStorage.setItem("authToken", token);
    localStorage.setItem("loggedInUser", JSON.stringify(user));
}

export function getUserRole() {
    return getLoggedInUser()?.role || "student";
}

export function getMenuForRole(role) {
    return ROLE_MENUS[normalizeRole(role)] || ROLE_MENUS.student;
}

export function getDashboardPath(role) {
    return DASHBOARD_PATHS[normalizeRole(role)] || "/";
}

export function canAccessRoute(role, path) {
    const allowedRoles = ROUTE_ACCESS[path];
    if (!allowedRoles) return false;
    return allowedRoles.includes(normalizeRole(role));
}

export function logout() {
    localStorage.removeItem("loggedInUser");
    localStorage.removeItem("authToken");
}

// "Hamza Tariq" -> "HT", "Admin" -> "A": the letters shown in avatar circles.
export function initialsOf(name) {
    const parts = String(name || "").trim().split(/\s+/).filter(Boolean);
    if (!parts.length) return "?";
    return (parts[0][0] + (parts.length > 1 ? parts[parts.length - 1][0] : "")).toUpperCase();
}
