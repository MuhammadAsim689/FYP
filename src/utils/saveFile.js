// Hands the browser a text file to save. The byte-order mark makes Excel read non-English names correctly.
export function saveTextFile(filename, text, type) {
    const url = URL.createObjectURL(new Blob(["﻿" + text], { type: `${type};charset=utf-8` }));
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}
