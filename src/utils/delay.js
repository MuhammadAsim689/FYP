// Demo/UX effect only: keep the "analysing" state visible for about two seconds so the result does not
// flash up instantly. The prediction request itself starts immediately and is not slowed down - this only
// holds back showing the result - and an error is thrown straight away (no waiting before reporting it).
export const PREDICTION_DELAY_MS = 2000;

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export async function withMinimumDelay(request, ms = PREDICTION_DELAY_MS) {
    const started = Date.now();
    const result = await request; // rejects immediately on failure
    const remaining = ms - (Date.now() - started);
    if (remaining > 0) await sleep(remaining);
    return result;
}
