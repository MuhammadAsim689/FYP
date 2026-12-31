import { useId, useState } from "react";

const ICONS = {
    mail: <><rect x="3" y="5" width="18" height="14" rx="2" /><path d="m3.5 7 8.5 6 8.5-6" /></>,
    lock: <><rect x="4" y="11" width="16" height="10" rx="2" /><path d="M8 11V8a4 4 0 0 1 8 0v3" /></>,
};

const Svg = ({ children }) => (
    <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.8"
         strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        {children}
    </svg>
);

export default function AuthField({ label, icon = "mail", type = "text", ...inputProps }) {
    const id = useId();
    const [visible, setVisible] = useState(false);
    const isPassword = type === "password";

    return (
        <div className="auth-field">
            <label htmlFor={id}>{label}</label>
            <div className="auth-input">
                <span className="auth-input-icon"><Svg>{ICONS[icon]}</Svg></span>
                <input id={id} type={isPassword && visible ? "text" : type} {...inputProps} />
                {isPassword && (
                    <button
                        type="button"
                        className="auth-reveal"
                        onClick={() => setVisible((v) => !v)}
                        aria-label={visible ? "Hide password" : "Show password"}
                        aria-pressed={visible}
                    >
                        <Svg>
                            {visible ? (
                                <><path d="M3 3l18 18" /><path d="M10.6 6.2A9.8 9.8 0 0 1 12 6c5 0 8.5 4 9.5 6a14 14 0 0 1-2.6 3.4" /><path d="M6.6 6.7A14 14 0 0 0 2.5 12c1 2 4.5 6 9.5 6 1.6 0 3-.4 4.2-1" /><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2" /></>
                            ) : (
                                <><path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12Z" /><circle cx="12" cy="12" r="3" /></>
                            )}
                        </Svg>
                    </button>
                )}
            </div>
        </div>
    );
}
