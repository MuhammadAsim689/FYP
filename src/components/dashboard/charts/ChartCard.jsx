// A graph with its title and a table of the same figures, so nothing depends on colour or hovering.
export default function ChartCard({ title, note, empty, columns, rows, wide = false, children }) {
    return (
        <section className={`card chart-box${wide ? " wide" : ""}`} aria-label={title}>
            <h2>{title}</h2>
            {note && <p className="chart-note">{note}</p>}

            {empty ? (
                <p className="empty-note">{empty}</p>
            ) : (
                <>
                    {children}
                    <details className="chart-table">
                        <summary>View as table</summary>
                        <table>
                            <thead>
                                <tr>{columns.map((c) => <th key={c}>{c}</th>)}</tr>
                            </thead>
                            <tbody>
                                {rows.map((cells) => (
                                    <tr key={cells[0]}>{cells.map((cell, i) => <td key={i}>{cell}</td>)}</tr>
                                ))}
                            </tbody>
                        </table>
                    </details>
                </>
            )}
        </section>
    );
}
