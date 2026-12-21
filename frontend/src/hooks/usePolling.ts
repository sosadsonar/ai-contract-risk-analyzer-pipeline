import { useEffect, useState } from "react";
import { getStatus } from "../api/client";
import type { StatusResponse } from "../api/types";
import { createPoller, TERMINAL_STATUSES } from "../lib/poller";

export function usePolling(sessionId: string) {
    const [status, setStatus] = useState<StatusResponse | null>(null);
    const [pollError, setPollError] = useState<string | null>(null);
    const [cycle, setCycle] = useState<{delay?: number; stopped?: boolean}>({});

    useEffect(() => {
        if (!sessionId || cycle.stopped) return;
        const controller = new AbortController();
        const poller = createPoller({
            initialDelayMs: cycle.delay,
            getStatus: () => getStatus(sessionId,controller.signal),
            onStatus: (res) => {
                setStatus(res);
                setPollError(null);
            },
            onError: (code) => {
                setPollError(code);
            },
        });

        return () => {
            poller.cancel();
            controller.abort();
        };
    }, [sessionId, cycle]);

    function restartPolling(initialStatus?: StatusResponse, retryAfterMs = 0) {
        setStatus(initialStatus ?? null);
        setPollError(null);
        setCycle({
            delay: Math.max(500, retryAfterMs),
            stopped: initialStatus && TERMINAL_STATUSES.has(initialStatus.status),
        });
    }

    return { status, pollError, restartPolling };
}
