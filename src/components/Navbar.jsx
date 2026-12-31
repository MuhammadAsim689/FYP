import { useNavigate } from "react-router-dom";

import { getLoggedInUser, initialsOf, logout, ROLE_LABELS } from "../utils/auth";

export default function Navbar() {
    const navigate = useNavigate();
    const user = getLoggedInUser();
    const roleLabel = ROLE_LABELS[user?.role] || "User";
    const displayEmail = user?.email || "Not signed in";
    // skip a leading title: "Dr. Ayesha Khan" is greeted as Ayesha
    const firstName = (user?.name || "").replace(/^((dr|prof|mr|mrs|ms|engr)\.?\s+)+/i, "").trim().split(/\s+/)[0];
    const today = new Date().toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });

    const handleLogout = () => {
        logout(); // clears the saved token and user
        navigate("/", { replace: true });
    };

    return (
        <div className="navbar">
            <div className="navbar-left">
                <strong>{firstName ? `Welcome back, ${firstName}` : "Welcome back"}</strong>
                <span>{today}</span>
            </div>

            <div className="navbar-right">
                <div className="admin-info">
                    <h4>{roleLabel}</h4>
                    <p>{displayEmail}</p>
                </div>
                <span className="avatar" aria-hidden="true">{initialsOf(user?.name)}</span>

                <button type="button" className="navbar-logout-btn" onClick={handleLogout}>
                    <i className="bi bi-box-arrow-right" aria-hidden="true" /> Logout
                </button>
            </div>
        </div>
    );
}
