// Shared Chart.js setup for the dashboard. The series colours were checked for colour-blind separation and
// contrast against the card surface; text always uses the neutral ink colours, never a series colour.
import { BarElement, CategoryScale, Chart, Legend, LinearScale, Tooltip } from "chart.js";

Chart.register(BarElement, CategoryScale, LinearScale, Legend, Tooltip);

export const COLORS = {
    surface: "#ffffff",
    blue: "#0a78a6",      // single series, and "On Track" beside "At Risk"
    critical: "#c4453c",  // At Risk / short attendance
    warning: "#d49a12",
    good: "#2f8a4c",
    neutral: "#7d8784",
    ink: "#16211f",
    mutedInk: "#626d6a",
    grid: "#e4e8e5",
};

const FONT = { family: "Inter Variable, Inter, Arial, sans-serif", size: 12 };

// Writes each bar's value at its end (single-series charts).
export const valueLabels = {
    id: "valueLabels",
    afterDatasetsDraw(chart) {
        const horizontal = chart.options.indexAxis === "y";
        const { ctx } = chart;
        ctx.save();
        ctx.fillStyle = COLORS.ink;
        ctx.font = `600 12px ${FONT.family}`;
        ctx.textAlign = horizontal ? "left" : "center";
        ctx.textBaseline = horizontal ? "middle" : "bottom";
        chart.getDatasetMeta(0).data.forEach((bar, i) => {
            const text = String(chart.data.datasets[0].data[i]);
            ctx.fillText(text, horizontal ? bar.x + 6 : bar.x, horizontal ? bar.y : bar.y - 4);
        });
        ctx.restore();
    },
};

// Options for a bar chart. `horizontal` puts the categories on the left (long names).
export function barOptions({ horizontal = false, stacked = false, max, legend = false } = {}) {
    const values = {
        beginAtZero: true,
        stacked,
        max,
        grace: max ? undefined : "10%", // room for the value above the longest bar
        grid: { color: COLORS.grid },
        border: { display: false },
        ticks: { color: COLORS.mutedInk, font: FONT, precision: 0 },
    };
    const categories = {
        stacked,
        grid: { display: false },
        border: { color: COLORS.grid },
        ticks: { color: COLORS.mutedInk, font: FONT, autoSkip: false },
    };
    return {
        indexAxis: horizontal ? "y" : "x",
        responsive: true,
        maintainAspectRatio: false,
        layout: { padding: { right: horizontal ? 36 : 0, top: horizontal ? 0 : 18 } },
        // hovering anywhere along a category shows its values, not only on the bar itself
        interaction: { mode: "index", axis: horizontal ? "y" : "x", intersect: false },
        scales: horizontal ? { x: values, y: categories } : { x: categories, y: values },
        plugins: {
            legend: legend
                ? { position: "top", align: "start", labels: { color: COLORS.ink, font: FONT, boxWidth: 12, boxHeight: 12 } }
                : { display: false },
            tooltip: { titleFont: FONT, bodyFont: FONT },
        },
    };
}

// Thin bars, rounded at the data end only.
export const barStyle = { maxBarThickness: 24, borderRadius: 4 };
