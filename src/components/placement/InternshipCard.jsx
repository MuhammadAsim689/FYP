import { useState } from "react";

import ApplicationStatus from "./ApplicationStatus";
import { formatDate } from "../../utils/dates";
import { criteriaText, opportunityFacts } from "./placementUtils";

// One internship as a student sees it: details, whether they are eligible, and the application form.
export default function InternshipCard({ opportunity: o, onApply }) {
    const [applying, setApplying] = useState(false);
    const [coverNote, setCoverNote] = useState("");
    const [resumeUrl, setResumeUrl] = useState("");
    const [sending, setSending] = useState(false);

    const handleSubmit = async (e) => {
        e.preventDefault();
        setSending(true);
        const ok = await onApply(o, { coverNote, resumeUrl: resumeUrl.trim() });
        setSending(false);
        if (ok) setApplying(false);
    };

    const status = () => {
        if (o.myApplication) {
            return (
                <p className="placement-muted">
                    You have applied: <ApplicationStatus status={o.myApplication.status} />
                </p>
            );
        }
        if (!o.acceptingApplications) return <p className="placement-muted">Applications are closed.</p>;
        if (!o.eligible) {
            return (
                <div className="created-warning">
                    <strong>You are not eligible for this internship</strong>
                    <ul className="placement-reasons">
                        {o.ineligibilityReasons.map((reason) => <li key={reason}>{reason}</li>)}
                    </ul>
                </div>
            );
        }
        if (!applying) {
            return (
                <div className="placement-actions">
                    <button type="button" className="btn-primary" onClick={() => setApplying(true)}>Apply now</button>
                </div>
            );
        }
        return (
            <form className="placement-apply" onSubmit={handleSubmit}>
                <div>
                    <label htmlFor={`cv-${o.id}`}>Résumé / portfolio link (optional)</label>
                    <input id={`cv-${o.id}`} type="url" pattern="[Hh][Tt][Tt][Pp][Ss]?://.+" maxLength={500}
                        title="A web address starting with http:// or https://" value={resumeUrl}
                        onChange={(e) => setResumeUrl(e.target.value)} placeholder="https://..." />
                </div>
                <div>
                    <label htmlFor={`note-${o.id}`}>Cover note (optional)</label>
                    <textarea id={`note-${o.id}`} rows={4} maxLength={2000} value={coverNote}
                        onChange={(e) => setCoverNote(e.target.value)}
                        placeholder="Why are you a good fit for this role?" />
                </div>
                <div className="placement-actions">
                    <button type="submit" className="save-btn" disabled={sending}>
                        {sending ? "Sending..." : "Submit application"}
                    </button>
                    <button type="button" className="btn-filter" onClick={() => setApplying(false)}>Cancel</button>
                </div>
            </form>
        );
    };

    return (
        <li className={`placement-item ${o.eligible ? "eligible" : ""}`}>
            <div className="placement-item-head">
                <div>
                    <h3>{o.title}</h3>
                    <p className="placement-muted">{o.company}</p>
                </div>
                <span className="placement-deadline">Apply by {formatDate(o.deadline)}</span>
            </div>

            <p className="placement-applied-for">{opportunityFacts(o)}</p>
            <p className="placement-text">{o.description}</p>
            <p className="placement-muted">Eligibility: {criteriaText(o)}</p>

            {status()}
        </li>
    );
}
