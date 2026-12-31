import { useEffect, useRef } from "react";

// A pop-up over the current page, used for editing without scrolling away. It closes with ✕, Escape or the
// form's own Cancel button - not by clicking outside, so typed changes are not lost by accident.
export default function Modal({ label, onClose, wide = false, children }) {
    const card = useRef(null);
    const close = useRef(onClose);

    useEffect(() => {
        close.current = onClose;
    });

    useEffect(() => {
        const opener = document.activeElement;
        card.current?.querySelector("input:not([disabled]), select:not([disabled]), textarea")?.focus({ preventScroll: true });
        const onKey = (e) => e.key === "Escape" && close.current();
        window.addEventListener("keydown", onKey);
        document.body.style.overflow = "hidden"; // the page behind stays where it was
        return () => {
            window.removeEventListener("keydown", onKey);
            document.body.style.overflow = "";
            opener?.focus?.({ preventScroll: true });
        };
    }, []);

    return (
        <div className="modal-backdrop">
            <div ref={card} className={`modal-card form-modal${wide ? " wide" : ""}`} role="dialog" aria-modal="true"
                aria-label={label}>
                <button type="button" className="modal-close" onClick={() => close.current()} aria-label="Close">✕</button>
                {children}
            </div>
        </div>
    );
}
