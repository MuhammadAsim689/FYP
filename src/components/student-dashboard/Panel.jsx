import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";

// A white dashboard card with an icon heading and, optionally, something on the right.
export default function Panel({ icon: Icon, title, aside, viewAll, className = "", children }) {
    return (
        <section className={`flex min-w-0 flex-col rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm ${className}`}>
            <header className="mb-4 flex items-center justify-between gap-3">
                <h2 className="flex items-center gap-2 text-[15px] font-semibold text-slate-900">
                    <Icon className="size-[18px] text-slate-500" aria-hidden="true" />
                    {title}
                </h2>
                {aside}
                {viewAll && (
                    <Link to={viewAll} className="flex items-center gap-1 text-xs font-medium whitespace-nowrap text-blue-700 no-underline hover:underline">
                        View all <ArrowRight className="size-3.5" aria-hidden="true" />
                    </Link>
                )}
            </header>
            {children}
        </section>
    );
}
