import { useId } from "react";

import "../../styles/Prediction.css";

// A ring that fills to the risk probability. Purely presentational: the number it shows is the model's own.
// `tone` is a riskTone() value ("high-risk" | "low-risk" | "medium-risk"); colour never carries the meaning alone,
// the percentage is written in the middle and the ring has an accessible label.
const STROKES = {
    "high-risk": ["#ff8a80", "#e5484d"],
    "medium-risk": ["#ffd166", "#f0a419"],
    "low-risk": ["#6ee7a0", "#22a55a"],
};

export default function RiskGauge({ probability, tone = "high-risk", size = 140, caption = "chance of risk" }) {
    const uid = useId().replace(/:/g, "");
    const stroke = Math.max(8, Math.round(size / 11));
    const radius = (size - stroke) / 2;
    const circumference = 2 * Math.PI * radius;
    const clamped = Math.min(1, Math.max(0, probability ?? 0));
    const percent = Math.round(clamped * 100);
    const [from, to] = STROKES[tone] ?? STROKES["high-risk"];
    const small = size < 100;

    return (
        <div
            className={`risk-gauge${small ? " small" : ""}`}
            style={{ width: size, height: size }}
            role="img"
            aria-label={`${percent}% ${caption}`}
        >
            <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
                <defs>
                    <linearGradient id={`gauge-${uid}`} x1="0" y1="0" x2="1" y2="1">
                        <stop offset="0%" stopColor={from} />
                        <stop offset="100%" stopColor={to} />
                    </linearGradient>
                </defs>
                <circle className="risk-gauge-track" cx={size / 2} cy={size / 2} r={radius} strokeWidth={stroke} fill="none" />
                <circle
                    className="risk-gauge-arc"
                    cx={size / 2}
                    cy={size / 2}
                    r={radius}
                    strokeWidth={stroke}
                    fill="none"
                    stroke={`url(#gauge-${uid})`}
                    strokeLinecap="round"
                    strokeDasharray={circumference}
                    style={{ "--c": circumference, "--off": circumference * (1 - clamped) }}
                    transform={`rotate(-90 ${size / 2} ${size / 2})`}
                />
            </svg>
            <div className="risk-gauge-label" aria-hidden="true">
                <strong>{percent}<small>%</small></strong>
                {!small && <span>{caption}</span>}
            </div>
        </div>
    );
}
