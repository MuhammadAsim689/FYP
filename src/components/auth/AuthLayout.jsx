import "../../styles/auth.css";

const icon = (paths) => (
    <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.8"
         strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        {paths}
    </svg>
);

const FEATURES = [
    {
        title: "Early warnings",
        text: "Spot students who may need support before results slip.",
        icon: icon(<><path d="M12 3 2.5 20h19L12 3Z" /><path d="M12 10v4" /><path d="M12 17.2v.1" /></>),
    },
    {
        title: "Explained results",
        text: "See which factors raise or lower each student's risk.",
        icon: icon(<><path d="M4 20V10" /><path d="M10 20V4" /><path d="M16 20v-7" /><path d="M22 20H2" /></>),
    },
    {
        title: "Marks & attendance",
        text: "Teachers record them once; students follow their progress.",
        icon: icon(<><rect x="4" y="3" width="16" height="18" rx="2" /><path d="m8.5 12 2.2 2.2 4.8-4.8" /></>),
    },
    {
        title: "Role-based access",
        text: "Admins, teachers and students see only what they need.",
        icon: icon(<><path d="M12 3 4 6v6c0 4.6 3.3 7.8 8 9 4.7-1.2 8-4.4 8-9V6l-8-3Z" /><path d="m9 12 2 2 4-4" /></>),
    },
];

export default function AuthLayout({ message, children }) {
    return (
        <div className="auth-page">
            <section className="auth-hero">
                <div className="auth-brand">
                    <span className="auth-logo" aria-hidden="true">
                        <svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" strokeWidth="1.8"
                             strokeLinecap="round" strokeLinejoin="round">
                            <path d="m2 9 10-5 10 5-10 5L2 9Z" />
                            <path d="M6 11.5V16c0 1.2 2.7 2.5 6 2.5s6-1.3 6-2.5v-4.5" />
                            <path d="M22 9v6" />
                        </svg>
                    </span>
                    <span className="auth-brand-text">University early-warning portal</span>
                </div>

                <h1 className="auth-title">
                    AI-Based Student Performance Predictor
                </h1>

                {message ? (
                    <p className="auth-lead">{message}</p>
                ) : (
                    <>
                        <p className="auth-lead">
                            A smarter way to notice who needs help early. The system reads each student's record,
                            predicts where support is needed, and explains why.
                        </p>

                        <ul className="auth-features">
                            {FEATURES.map((f) => (
                                <li key={f.title}>
                                    <span className="auth-feature-icon">{f.icon}</span>
                                    <div>
                                        <strong>{f.title}</strong>
                                        <span>{f.text}</span>
                                    </div>
                                </li>
                            ))}
                        </ul>
                    </>
                )}
            </section>

            <main className="auth-panel">{children}</main>
        </div>
    );
}
