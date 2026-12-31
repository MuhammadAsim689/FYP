// Lets a page tell the sidebar that a count it shows has changed.
const REFRESH_BADGES = "badges:refresh";

export const refreshBadges = () => window.dispatchEvent(new Event(REFRESH_BADGES));

export function onBadgeRefresh(handler) {
    window.addEventListener(REFRESH_BADGES, handler);
    return () => window.removeEventListener(REFRESH_BADGES, handler);
}
