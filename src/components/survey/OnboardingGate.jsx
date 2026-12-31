import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";

import { studentsApi } from "../../services/api";

// Wraps every page. A student who has not filled in their behavioural profile sees a reminder card on
// whichever page they are on - it never blocks the portal. Everyone else passes straight through.
export default function OnboardingGate({ role, children }) {
    const location = useLocation();
    const [incomplete, setIncomplete] = useState(false);
    const [dismissed, setDismissed] = useState(false);

    useEffect(() => {
        if (role !== "student") return;
        studentsApi
            .me()
            .then((me) => setIncomplete(!me.hasCompletedBehavioralSurvey))
            .catch(() => {}); // pages show their own load errors
    }, [role]);

    const showReminder = incomplete && !dismissed && location.pathname !== "/profile";

    return (
        <>
            {children}

            {showReminder && (
                <aside className="profile-reminder" role="status">
                    <h3>Complete Your Behavioral Profile</h3>
                    <p>
                        Tell us about your study habits and routine. It takes a minute and helps the AI give you
                        fair, personal advice.
                    </p>
                    <div className="reminder-actions">
                        <Link to="/profile" className="btn-primary">Complete Profile</Link>
                        <button type="button" className="btn-link" onClick={() => setDismissed(true)}>Later</button>
                    </div>
                </aside>
            )}
        </>
    );
}
