import { formatDate } from "../../utils/dates";

export const APPLICATION_STATUSES = ["pending", "shortlisted", "accepted", "rejected"];

export const STATUS_LABELS = {
    pending: "Pending",
    shortlisted: "Shortlisted",
    accepted: "Accepted",
    rejected: "Rejected",
};

export const WORK_MODES = { onsite: "On-site", remote: "Remote", hybrid: "Hybrid" };

// Server timestamps carry a time zone; show the date in the viewer's own.
export const formatTimestamp = (value) => formatDate(new Date(value).toLocaleDateString("en-CA"));

// "Karachi · Hybrid · 3 months · PKR 25,000" - only the parts that were filled in.
export const opportunityFacts = (o) =>
    [o.location, WORK_MODES[o.workMode], o.duration, o.stipend && `Stipend: ${o.stipend}`]
        .filter(Boolean)
        .join(" · ");

export const criteriaText = (o) =>
    [
        o.minCgpa != null && `CGPA ${o.minCgpa.toFixed(2)} or higher`,
        o.maxBacklogs != null && `at most ${o.maxBacklogs} backlog(s)`,
        o.minSemester != null && `semester ${o.minSemester} or above`,
        o.departments.length > 0 && o.departments.join(", "),
    ]
        .filter(Boolean)
        .join(" · ") || "Open to all students";
