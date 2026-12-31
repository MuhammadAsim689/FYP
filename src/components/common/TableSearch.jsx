// Live search box for tables: filters as you type, no button needed.
export default function TableSearch({ value, onChange, placeholder = "Search..." }) {
    return (
        <div className="table-search">
            <input
                type="search"
                value={value}
                onChange={(e) => onChange(e.target.value)}
                placeholder={placeholder}
                aria-label={placeholder}
            />
            {value && (
                <button type="button" className="table-search-clear" onClick={() => onChange("")} aria-label="Clear search">
                    ✕
                </button>
            )}
        </div>
    );
}
