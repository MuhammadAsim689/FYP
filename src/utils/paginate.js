export const PAGE_SIZE = 25;

// One page of `rows`. A page number outside the range is pulled back in (e.g. after deleting the last row).
export function paginate(rows, page, size = PAGE_SIZE) {
    const pages = Math.max(1, Math.ceil(rows.length / size));
    const current = Math.min(Math.max(1, page), pages);
    const start = (current - 1) * size;
    return {
        rows: rows.slice(start, start + size),
        page: current,
        pages,
        total: rows.length,
        from: rows.length ? start + 1 : 0,
        to: Math.min(start + size, rows.length),
    };
}
