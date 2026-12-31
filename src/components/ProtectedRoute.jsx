import { Navigate } from "react-router-dom";

import OnboardingGate from "./survey/OnboardingGate";
import { canAccessRoute, getDashboardPath, getLoggedInUser } from "../utils/auth";

export default function ProtectedRoute({ children, path }) {
    const user = getLoggedInUser();

    if (!user) {
        return <Navigate to="/" replace />;
    }

    if (!canAccessRoute(user.role, path)) {
        return <Navigate to={getDashboardPath(user.role)} replace />;
    }

    // Students who have not done the behavioural survey are asked to on whichever page they land.
    return <OnboardingGate role={user.role}>{children}</OnboardingGate>;
}
