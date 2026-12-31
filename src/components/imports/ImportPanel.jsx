import { useRef, useState } from "react";

import Pagination from "../common/Pagination";
import usePagination from "../../utils/usePagination";
import { credentialsCsv, importableCount, problemsFirst } from "../../utils/importUtils";
import { saveTextFile } from "../../utils/saveFile";

const ACTIONS = { create: "New", update: "Update", unchanged: "No change", error: "Error" };

// The three steps of a bulk upload: download the template, check a file (nothing is saved), then save it.
//   upload(file, commit) -> { committed, rows, summary, ignoredColumns, notes, credentials }
export default function ImportPanel({ upload, downloadTemplate, onImported }) {
    const [file, setFile] = useState(null);
    const [report, setReport] = useState(null);
    const [busy, setBusy] = useState("");
    const [error, setError] = useState("");
    const [onlyProblems, setOnlyProblems] = useState(false);
    const input = useRef(null);

    const rows = report ? problemsFirst(report.rows) : [];
    const shown = onlyProblems ? rows.filter((r) => r.errors.length || r.warnings.length) : rows;
    const page = usePagination(shown, `${file?.name}|${report?.committed}|${onlyProblems}`, 10);
    const ready = report ? importableCount(report.summary) : 0;

    const run = async (label, work) => {
        setBusy(label);
        setError("");
        try {
            await work();
        } catch (err) {
            setError(err.message);
        } finally {
            setBusy("");
        }
    };

    const check = (chosen) =>
        run("check", async () => {
            setFile(chosen);
            setReport(null);
            setOnlyProblems(false);
            setReport(await upload(chosen, false));
        });

    const save = () =>
        run("save", async () => {
            const result = await upload(file, true);
            setReport(result);
            await onImported?.();
        });

    const downloadPasswords = () =>
        saveTextFile("new_student_passwords.csv", credentialsCsv(report.credentials), "text/csv");

    return (
        <div className="import-panel">
            <div className="import-steps">
                <button type="button" className="btn-filter" disabled={Boolean(busy)}
                    onClick={() => run("template", downloadTemplate)}>
                    <i className="bi bi-download" aria-hidden="true" /> Download Excel template
                </button>
                <button type="button" className="btn-primary" disabled={Boolean(busy)} onClick={() => input.current.click()}>
                    <i className="bi bi-upload" aria-hidden="true" /> Choose filled file
                </button>
                <input ref={input} type="file" accept=".xlsx,.csv" hidden
                    onChange={(e) => {
                        const chosen = e.target.files?.[0];
                        e.target.value = ""; // choosing the same file again (after fixing it) must work
                        if (chosen) check(chosen);
                    }} />
                {file && <span className="import-file">{file.name}</span>}
            </div>

            {busy === "check" && <p className="loading-text">Checking the file...</p>}
            {busy === "save" && <p className="loading-text">Saving... this can take a minute for a large file.</p>}
            {error && <p className="prediction-error" role="alert">{error}</p>}

            {report && (
                <>
                    {report.committed ? (
                        <p className="survey-ok" role="status">
                            Saved: {report.summary.create} new and {report.summary.update} updated.
                        </p>
                    ) : (
                        <p className={report.summary.error ? "prediction-error" : "import-summary"} role="status">
                            {report.summary.error
                                ? `${report.summary.error} row(s) have errors. Nothing can be saved until the file is fixed.`
                                : "Checked. Nothing is saved yet."}{" "}
                            New: {report.summary.create} · Update: {report.summary.update} · No change:{" "}
                            {report.summary.unchanged} · Errors: {report.summary.error}
                        </p>
                    )}

                    {report.ignoredColumns.length > 0 && (
                        <p className="warn-text">Columns not used: {report.ignoredColumns.join(", ")}.</p>
                    )}
                    {report.notes.map((note) => <p key={note} className="import-note">{note}</p>)}

                    {report.credentials.length > 0 && (
                        <div className="credential-box">
                            <p>
                                {report.credentials.length} new account(s). Their temporary passwords are shown only
                                now - download them before closing.
                            </p>
                            <button type="button" className="btn-primary" onClick={downloadPasswords}>
                                <i className="bi bi-download" aria-hidden="true" /> Download passwords
                            </button>
                        </div>
                    )}

                    <label className="import-filter">
                        <input type="checkbox" checked={onlyProblems} onChange={(e) => setOnlyProblems(e.target.checked)} />
                        Show only rows with errors or warnings
                    </label>

                    <div className="import-table">
                        <table>
                            <thead>
                                <tr>
                                    <th>Row</th>
                                    <th>Student ID</th>
                                    <th>Name</th>
                                    <th>Result</th>
                                    <th>Details</th>
                                </tr>
                            </thead>
                            <tbody>
                                {page.rows.map((r) => (
                                    <tr key={r.row}>
                                        <td>{r.row}</td>
                                        <td>{r.studentCode || "—"}</td>
                                        <td>{r.name || "—"}</td>
                                        <td><span className={`import-badge ${r.action}`}>{ACTIONS[r.action]}</span></td>
                                        <td>
                                            {r.action === "unchanged" && r.details.length === 0 && (
                                                <div className="import-note">Already in the system with the same data.</div>
                                            )}
                                            {r.errors.map((m) => <div key={m} className="import-error">{m}</div>)}
                                            {r.details.map((m) => <div key={m}>{m}</div>)}
                                            {r.warnings.map((m) => <div key={m} className="warn-text">{m}</div>)}
                                        </td>
                                    </tr>
                                ))}
                                {shown.length === 0 && (
                                    <tr><td colSpan="5" style={{ textAlign: "center" }}>No rows to show.</td></tr>
                                )}
                            </tbody>
                        </table>
                    </div>
                    <Pagination view={page} />

                    {!report.committed && (
                        <button type="button" className="save-btn import-save" onClick={save}
                            disabled={Boolean(busy) || ready === 0}>
                            {ready === 0 && !report.summary.error ? "Nothing to save" : `Save ${ready} row(s)`}
                        </button>
                    )}
                </>
            )}
        </div>
    );
}
