// How many rows saving would write. Nothing can be saved while any row has an error.
export const importableCount = (summary) => (summary.error ? 0 : summary.create + summary.update);

// Rows with errors first, otherwise in file order.
export const problemsFirst = (rows) =>
    [...rows].sort((a, b) => Number(b.errors.length > 0) - Number(a.errors.length > 0) || a.row - b.row);

// One CSV cell. Text starting like a formula gets a leading apostrophe so a spreadsheet shows it as text.
export function csvCell(value) {
    let text = String(value ?? "");
    if (/^[=+\-@\t\r]/.test(text)) text = `'${text}`;
    return /[",\n\r]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

// The new accounts' temporary passwords as a CSV file that opens in Excel. The server's passwords start with a
// letter and have no punctuation, so they are never altered.
export function credentialsCsv(credentials) {
    const lines = credentials.map((c) =>
        [c.studentCode, c.name, c.email, c.temporaryPassword].map(csvCell).join(","));
    return ["Student ID,Name,Email,Temporary Password", ...lines].join("\r\n");
}
