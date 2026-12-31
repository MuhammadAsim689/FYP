// Controls for a usePagination() view. Hidden while everything fits on one page.
export default function Pagination({ view }) {
    if (view.pages <= 1) return null;

    return (
        <nav className="pagination" aria-label="Table pages">
            <span>Showing {view.from}–{view.to} of {view.total}</span>
            <div>
                <button type="button" className="btn-filter" disabled={view.page === 1}
                    onClick={() => view.setPage(view.page - 1)}>
                    ‹ Previous
                </button>
                <span>Page {view.page} of {view.pages}</span>
                <button type="button" className="btn-filter" disabled={view.page === view.pages}
                    onClick={() => view.setPage(view.page + 1)}>
                    Next ›
                </button>
            </div>
        </nav>
    );
}
