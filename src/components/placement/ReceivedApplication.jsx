import { useState } from "react";

import ApplicationStatus from "./ApplicationStatus";
import { formatTimestamp } from "./placementUtils";

const DECISIONS = [
    { status: "shortlisted", label: "Shortlist", className: "edit-btn" },
    { status: "accepted", label: "Accept", className: "save-btn" },
    { status: "rejected", label: "Reject", className: "delete-btn" },
    { status: "pending", label: "Back to pending", className: "btn-filter" },
];

// One application as the admin receives it, with the decision buttons.
export default function ReceivedApplication({ application: a, onReview }) {
    const [remarks, setRemarks] = useState(a.remarks ?? "");
    const [saving, setSaving] = useState(false);

    const decide = async (status) => {
        setSaving(true);
        await onReview(a.id, { status, remarks });
        setSaving(false);
    };

    return (
        <li className="placement-item">
            <div className="placement-item-head">
                <div>
                    <h3>{a.studentName}</h3>
                    <p className="placement-muted">
                        {a.studentCode ?? a.studentId} · <a href={`mailto:${a.studentEmail}`}>{a.studentEmail}</a>
                    </p>
                </div>
                <ApplicationStatus status={a.status} />
            </div>

            <p className="placement-applied-for">
                Applied for <strong>{a.title}</strong> at {a.company} on {formatTimestamp(a.appliedAt)}
            </p>
            <p className="placement-muted">
                {a.department ?? "No department"} · Semester {a.semester ?? "—"} · CGPA {a.cgpa ?? "—"} · Backlogs{" "}
                {a.backlogs ?? "—"}
            </p>
            {!a.eligible && (
                <p className="warn-text">
                    No longer meets the current criteria: {a.ineligibilityReasons.join(" ")}
                </p>
            )}

            {a.coverNote && <p className="placement-text">{a.coverNote}</p>}
            {a.resumeUrl && (
                <p>
                    <a href={a.resumeUrl} target="_blank" rel="noopener noreferrer">Open résumé link</a>
                </p>
            )}

            <label className="placement-label" htmlFor={`remarks-${a.id}`}>
                Message to the student (they can read this)
            </label>
            <textarea id={`remarks-${a.id}`} rows={2} maxLength={1000} value={remarks}
                onChange={(e) => setRemarks(e.target.value)} placeholder="Optional: interview date, next steps..." />

            <div className="placement-actions">
                {DECISIONS.filter((d) => d.status !== a.status).map((d) => (
                    <button key={d.status} type="button" className={d.className} disabled={saving}
                        onClick={() => decide(d.status)}>
                        {d.label}
                    </button>
                ))}
                {remarks !== (a.remarks ?? "") && (
                    <button type="button" className="btn-primary" disabled={saving} onClick={() => decide(a.status)}>
                        Save message
                    </button>
                )}
            </div>
        </li>
    );
}
