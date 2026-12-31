// Case-insensitive match of `query` against any of the given fields of a row.
export function matchesSearch(row, query, fields) {
    const q = query.trim().toLowerCase();
    if (!q) return true;
    return fields.some((f) => String(row[f] ?? "").toLowerCase().includes(q));
}
