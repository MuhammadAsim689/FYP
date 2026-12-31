import { useEffect, useState } from "react";

import { healthApi } from "../services/api";

// "checking" on first load, "down" while the back end cannot be reached (it is retried every 2 s), then "ready".
export default function useServerStatus() {
    const [status, setStatus] = useState("checking");

    useEffect(() => {
        let stopped = false;
        let timer;

        const check = async () => {
            try {
                await healthApi.check();
                if (!stopped) setStatus("ready");
            } catch {
                if (stopped) return;
                setStatus("down");
                timer = setTimeout(check, 2000);
            }
        };

        check();
        return () => {
            stopped = true;
            clearTimeout(timer);
        };
    }, []);

    return status;
}
