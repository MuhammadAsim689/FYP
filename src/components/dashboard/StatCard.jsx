import { Link } from "react-router-dom";

// A dashboard figure. With `to` the whole card links to the page that does the work.
export default function StatCard({ label, value, note, tone = "", to }) {
    const body = (
        <>
            <h3>{label}</h3>
            <h2>{value}</h2>
            <p>{note}</p>
        </>
    );
    const className = `stat-card ${tone}`.trim();

    return to ? (
        <Link to={to} className={className}>{body}</Link>
    ) : (
        <div className={className}>{body}</div>
    );
}
