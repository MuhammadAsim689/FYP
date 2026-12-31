import { STATUS_LABELS } from "./placementUtils";

export default function ApplicationStatus({ status }) {
    return <span className={`placement-badge ${status}`}>{STATUS_LABELS[status] ?? status}</span>;
}
