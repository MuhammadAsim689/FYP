import { useCallback, useEffect, useState } from "react";

import Sidebar from "../components/Sidebar";
import Navbar from "../components/Navbar";
import ApplicationStatus from "../components/placement/ApplicationStatus";
import InternshipCard from "../components/placement/InternshipCard";
import { formatTimestamp } from "../components/placement/placementUtils";

import { placementsApi } from "../services/api";

// Student side of the placement module: browse internships, apply when eligible, track own applications.
export default function StudentPlacements() {
    const [opportunities, setOpportunities] = useState([]);
    const [applications, setApplications] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    const loadData = useCallback(
        () =>
            Promise.all([placementsApi.opportunities(), placementsApi.myApplications()])
                .then(([o, a]) => {
                    setOpportunities(o);
                    setApplications(a);
                })
                .catch((err) => setError(err.message))
                .finally(() => setLoading(false)),
        []
    );

    useEffect(() => {
        loadData();
    }, [loadData]);

    const apply = async (opportunity, details) => {
        try {
            await placementsApi.apply(opportunity.id, details);
            alert("Application submitted!");
            await loadData();
            return true;
        } catch (err) {
            alert(err.message);
            await loadData(); // the internship may have closed or its criteria changed meanwhile
            return false;
        }
    };

    const withdraw = async (application) => {
        if (!window.confirm(`Withdraw your application for "${application.title}"?`)) return;
        try {
            await placementsApi.withdraw(application.id);
        } catch (err) {
            alert(err.message);
        }
        await loadData();
    };

    // The server only sends internships this student is eligible for (plus ones they applied to).
    // Closed ones they applied to appear under "My Applications" only.
    const open = opportunities.filter((o) => o.acceptingApplications);

    return (
        <div className="dashboard">
            <Sidebar />

            <div className="main-content">
                <Navbar />

                <div className="content">
                    <div className="page-header">
                        <h1>Placements</h1>
                        <p>Internships you are eligible for. Apply and track your applications here.</p>
                    </div>

                    {loading ? (
                        <p className="loading-text">Loading placements...</p>
                    ) : error ? (
                        <p className="loading-text">{error}</p>
                    ) : (
                        <>
                            <div className="card">
                                <div className="table-header">
                                    <h2>My Applications</h2>
                                </div>
                                <div className="placement-table">
                                    <table>
                                        <thead>
                                            <tr>
                                                <th>Internship</th>
                                                <th>Applied On</th>
                                                <th>Status</th>
                                                <th>Message from Admin</th>
                                                <th>Actions</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            {applications.length > 0 ? (
                                                applications.map((a) => (
                                                    <tr key={a.id}>
                                                        <td>
                                                            <strong>{a.title}</strong>
                                                            <small>{a.company}</small>
                                                        </td>
                                                        <td>{formatTimestamp(a.appliedAt)}</td>
                                                        <td><ApplicationStatus status={a.status} /></td>
                                                        <td className="placement-message">{a.remarks || "—"}</td>
                                                        <td>
                                                            {a.status === "pending" ? (
                                                                <button type="button" className="delete-btn"
                                                                    onClick={() => withdraw(a)}>
                                                                    Withdraw
                                                                </button>
                                                            ) : "—"}
                                                        </td>
                                                    </tr>
                                                ))
                                            ) : (
                                                <tr>
                                                    <td colSpan="5" style={{ textAlign: "center" }}>
                                                        You have not applied to any internship yet.
                                                    </td>
                                                </tr>
                                            )}
                                        </tbody>
                                    </table>
                                </div>
                            </div>

                            <div className="card">
                                <div className="table-header">
                                    <h2>Open Internships</h2>
                                </div>

                                {open.length > 0 ? (
                                    <ul className="placement-list">
                                        {open.map((o) => (
                                            <InternshipCard key={o.id} opportunity={o} onApply={apply} />
                                        ))}
                                    </ul>
                                ) : (
                                    <p className="placement-muted">
                                        There is no open internship you are eligible for right now.
                                    </p>
                                )}
                            </div>
                        </>
                    )}
                </div>
            </div>
        </div>
    );
}
