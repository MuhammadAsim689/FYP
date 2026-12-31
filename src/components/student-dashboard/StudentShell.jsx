import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
    Award, Bell, Briefcase, CalendarCheck, ChartColumn, CircleUser, Cpu, GraduationCap, Landmark, LayoutDashboard,
    Lightbulb, LogOut, Menu, Settings, X,
} from "lucide-react";

import { logout } from "../../utils/auth";
import "./tailwind.css";

// There is no separate recommendations page: the Alerts page lists the advice for every at-risk course.
const NAV = [
    { to: "/student", icon: LayoutDashboard, label: "Student Dashboard" },
    { to: "/attendance", icon: CalendarCheck, label: "My Attendance" },
    { to: "/marks", icon: Award, label: "My Marks" },
    { to: "/prediction", icon: Cpu, label: "My Prediction" },
    { to: "/alerts", icon: Lightbulb, label: "Recommendations" },
    { to: "/student/placements", icon: Briefcase, label: "Placements" },
    { to: "/alerts", icon: Bell, label: "Alerts", badge: true },
    { to: "/profile", icon: CircleUser, label: "Profile" },
    { to: "/settings", icon: Settings, label: "Settings" },
];

function Badge({ count, className = "" }) {
    if (!count) return null;
    return (
        <span className={`flex h-5 min-w-5 items-center justify-center rounded-full bg-red-600 px-1.5 text-[11px] font-semibold text-white tabular-nums ${className}`}>
            {count}
        </span>
    );
}

function Sidebar({ alertCount, open, onClose }) {
    const { pathname } = useLocation();
    return (
        <aside className={`fixed inset-y-0 left-0 z-30 flex w-64 shrink-0 flex-col overflow-y-auto sd-sidebar lg:sticky lg:top-0 lg:h-screen lg:translate-x-0 ${open ? "translate-x-0" : "max-lg:invisible max-lg:-translate-x-full"}`}>
            <div className="flex items-center gap-3 border-b border-white/10 px-5 py-4">
                <span className="flex size-10 items-center justify-center rounded-xl bg-gradient-to-br from-amber-300 to-amber-500 text-[#0b2733] shadow-lg shadow-amber-500/30">
                    <GraduationCap className="size-5" aria-hidden="true" />
                </span>
                <span className="sd-display flex flex-col leading-tight"><span className="text-[17px] font-bold text-white">Student Portal</span><span className="text-[11px] font-medium text-cyan-200/70">AI Performance Predictor</span></span>
                <button type="button" onClick={onClose} aria-label="Close menu" className="ml-auto border-0 bg-transparent p-1 text-slate-300 hover:bg-white/10 lg:hidden">
                    <X className="size-5" aria-hidden="true" />
                </button>
            </div>

            <nav className="flex flex-col gap-1 p-3 pl-4" aria-label="Student">
                {NAV.map(({ to, icon: Icon, label, badge }) => {
                    const active = pathname === to;
                    return (
                        <Link
                            key={label}
                            to={to}
                            aria-current={active ? "page" : undefined}
                            className={`relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-[13.5px] no-underline transition ${active ? "bg-gradient-to-r from-amber-400/20 to-white/10 font-semibold text-white ring-1 ring-white/10" : "text-slate-300 hover:bg-white/10 hover:text-white"}`}
                        >
                            {active && <span className="absolute inset-y-2.5 -left-3 w-1 rounded-r-full bg-amber-400 shadow-[0_0_12px_rgba(245,165,36,0.7)]" />}
                            <Icon className="size-[18px]" aria-hidden="true" />
                            <span>{label}</span>
                            {badge && <Badge count={alertCount} className="ml-auto" />}
                        </Link>
                    );
                })}
            </nav>

            <div className="mt-auto p-4">
                <div className="flex items-center gap-3 rounded-2xl border border-solid border-white/10 bg-white/5 p-3">
                    <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-white/10 text-cyan-200">
                        <Landmark className="size-5" strokeWidth={1.5} aria-hidden="true" />
                    </span>
                    <p className="text-[11.5px] leading-snug text-slate-300">
                        <strong className="block text-[12.5px] font-semibold text-white">COMSATS University Islamabad</strong>
                        Abbottabad Campus
                    </p>
                </div>
            </div>
        </aside>
    );
}

// Sidebar, page heading and account area of the Student Dashboard.
export default function StudentShell({ title, description, student, alertCount, children }) {
    const navigate = useNavigate();
    const [menuOpen, setMenuOpen] = useState(false);

    const handleLogout = () => {
        logout(); // clears the saved token and user
        navigate("/", { replace: true });
    };

    return (
        <div className="sd-root flex min-h-screen text-slate-900">
            <Sidebar alertCount={alertCount} open={menuOpen} onClose={() => setMenuOpen(false)} />
            {menuOpen && <div className="fixed inset-0 z-20 bg-slate-900/40 lg:hidden" onClick={() => setMenuOpen(false)} />}

            <main className="flex min-w-0 flex-1 flex-col gap-5 p-4 sm:p-6">
                <header className="flex flex-wrap items-center justify-between gap-4">
                    <div className="flex items-center gap-3">
                        <button type="button" onClick={() => setMenuOpen(true)} aria-label="Open menu" className="rounded-lg border border-slate-200 bg-white p-2 lg:hidden">
                            <Menu className="size-5" aria-hidden="true" />
                        </button>
                        <div>
                            <h1 className="flex items-center gap-2 text-[28px] font-extrabold tracking-tight text-slate-900">
                                <span className="flex size-9 items-center justify-center rounded-xl bg-cyan-700 text-white shadow-md shadow-cyan-700/30"><ChartColumn className="size-5" aria-hidden="true" /></span>
                                {title}
                            </h1>
                            <p className="text-sm text-slate-500">{description}</p>
                        </div>
                    </div>

                    <div className="flex items-center gap-4">
                        <Link to="/alerts" aria-label={`Alerts: ${alertCount ?? 0}`} className="relative flex size-10 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-600 shadow-sm hover:bg-slate-50">
                            <Bell className="size-5" aria-hidden="true" />
                            <Badge count={alertCount} className="absolute -top-1.5 -right-1.5" />
                        </Link>
                        {student && (
                            <div className="hidden text-right sm:block">
                                <p className="text-sm font-semibold text-slate-900">{student.name}</p>
                                <p className="text-xs text-slate-500">{student.email}</p>
                            </div>
                        )}
                        <button type="button" onClick={handleLogout} className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 shadow-sm hover:bg-slate-50">
                            <LogOut className="size-4" aria-hidden="true" /> Logout
                        </button>
                    </div>
                </header>

                {children}
            </main>
        </div>
    );
}
