import { useState } from "react";

import { PAGE_SIZE, paginate } from "./paginate";

// Client-side paging for a table. Change `resetKey` (search text, filters) to go back to page 1.
export default function usePagination(rows, resetKey = "", size = PAGE_SIZE) {
    const [state, setState] = useState({ key: resetKey, page: 1 });
    if (state.key !== resetKey) {
        setState({ key: resetKey, page: 1 });
    }
    const view = paginate(rows, state.key === resetKey ? state.page : 1, size);
    return { ...view, setPage: (page) => setState({ key: resetKey, page }) };
}
