import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import {
    getLoggedInUser,
    getMenuForRole,
    getUserRole,
    initialsOf,
    ROLE_LABELS,
    SIDEBAR_TITLES,
} from "../utils/auth";
import { alertsApi, placementsApi } from "../services/api";
import { onBadgeRefresh } from "../utils/events";
import { countStudents, pendingApplications } from "../utils/stats";

// The one red count each role gets in the menu.
//   admin: internship applications waiting   teacher: students At Risk   student: their own At Risk courses
function loadBadge(role) {
    if (role === "admin") {
        return placementsApi.opportunities().then((list) => {
            const count = pendingApplications(list);
            return { path: "/admin/placements", count, label: `${count} application(s) waiting` };
        });
    }
    return alertsApi.current().then((r) => {
        const count = role === "teacher" ? countStudents(r.alerts) : r.count;
        const label = role === "teacher" ? `${count} student(s) at risk` : `${count} alert(s)`;
        return { path: "/alerts", count, label };
    });
}

export default function Sidebar() {
    const location = useLocation();
    const role = getUserRole();
    const menuItems = getMenuForRole(role);
    const sidebarTitle = SIDEBAR_TITLES[role] || SIDEBAR_TITLES.student;
    const user = getLoggedInUser();

    const [badge, setBadge] = useState(null);
    useEffect(() => {
        let stale = false;
        const load = () =>
            loadBadge(role)
                .then((b) => !stale && setBadge(b))
                .catch(() => {}); // the sidebar must never get in the way of the page
        load();
        const stopListening = onBadgeRefresh(load);
        return () => {
            stale = true;
            stopListening();
        };
    }, [role]);

    const isActive = (path) => {
        return location.pathname === path ? "active-link" : "";
    };

    return (
        <div className="sidebar">
            <div className="sidebar-logo">
                <i className="bi bi-mortarboard-fill sidebar-logo-icon" aria-hidden="true" />
                <div className="sidebar-brand">
                    <span>{sidebarTitle}</span>
                    <small>AI Performance Predictor</small>
                </div>
            </div>

            <p className="sidebar-section">Menu</p>
            <ul className="sidebar-menu">
                {menuItems.map((item) => (
                    <li key={item.path}>
                        <Link className={isActive(item.path)} to={item.path}>
                            <i className={`bi bi-${item.icon}`} aria-hidden="true" />
                            <span className="sidebar-label">{item.label}</span>
                            {badge?.path === item.path && badge.count > 0 && (
                                <span className="nav-badge" aria-label={badge.label} title={badge.label}>
                                    {badge.count}
                                </span>
                            )}
                        </Link>
                    </li>
                ))}
            </ul>

            <div className="sidebar-footer">
                <div className="sidebar-tip">
                    <i className="bi bi-stars" aria-hidden="true" />
                    <div>
                        <strong>AI early warning</strong>
                        <span>Risk scores refresh whenever marks or attendance change.</span>
                    </div>
                </div>
                <div className="sidebar-user">
                    <span className="avatar" aria-hidden="true">{initialsOf(user?.name)}</span>
                    <div>
                        <strong>{user?.name || "Signed in"}</strong>
                        <span>{ROLE_LABELS[user?.role] || "User"}</span>
                    </div>
                </div>
            </div>
        </div>
    );
}
