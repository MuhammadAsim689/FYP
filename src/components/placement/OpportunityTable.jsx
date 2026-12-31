import { formatDate } from "../../utils/dates";
import { criteriaText } from "./placementUtils";

// Admin list of every internship.
export default function OpportunityTable({ opportunities, onEdit, onDelete, onViewApplications }) {
    return (
        <div className="placement-table">
            <table>
                <thead>
                    <tr>
                        <th>Internship</th>
                        <th>Eligibility</th>
                        <th>Apply By</th>
                        <th>Status</th>
                        <th>Applications</th>
                        <th>Actions</th>
                    </tr>
                </thead>
                <tbody>
                    {opportunities.length > 0 ? (
                        opportunities.map((o) => (
                            <tr key={o.id}>
                                <td>
                                    <strong>{o.title}</strong>
                                    <small>{o.company}</small>
                                </td>
                                <td>{criteriaText(o)}</td>
                                <td>{formatDate(o.deadline)}</td>
                                <td>
                                    <span className={`placement-badge ${o.acceptingApplications ? "open" : "closed"}`}>
                                        {o.acceptingApplications ? "Open" : o.isOpen ? "Deadline passed" : "Closed"}
                                    </span>
                                </td>
                                <td>
                                    {o.applicationCount > 0 ? (
                                        <button type="button" className="btn-link" onClick={() => onViewApplications(o)}>
                                            View {o.applicationCount}
                                            {o.pendingCount > 0 && ` (${o.pendingCount} pending)`}
                                        </button>
                                    ) : (
                                        <span className="not-held">None yet</span>
                                    )}
                                </td>
                                <td className="placement-row-actions">
                                    <button type="button" className="edit-btn" onClick={() => onEdit(o)}>Edit</button>
                                    <button type="button" className="delete-btn" onClick={() => onDelete(o)}>Delete</button>
                                </td>
                            </tr>
                        ))
                    ) : (
                        <tr>
                            <td colSpan="6" style={{ textAlign: "center" }}>No internships found.</td>
                        </tr>
                    )}
                </tbody>
            </table>
        </div>
    );
}
