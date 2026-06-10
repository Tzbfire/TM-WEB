"use client";

import * as React from "react";
import { endpoints } from "@/lib/api/endpoints";
import type { JobEvent } from "@/lib/api/types";
import { parseJobEvent } from "@/lib/sse/task-events";
import { useEventSource } from "@/lib/sse/use-event-source";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export function useTaskEvents(jobId: string, initialEvents: JobEvent[] = [], enabled = true) {
  const [current, setCurrent] = React.useState<JobEvent[]>(initialEvents);
  const parse = React.useCallback(parseJobEvent, []);
  const onEvent = React.useCallback((event: JobEvent) => {
    setCurrent((events) => [...events, event].slice(-500));
  }, []);

  const stream = useEventSource<JobEvent>({
    url: jobId ? `${API_BASE_URL}${endpoints.taskEvents(jobId)}` : undefined,
    enabled,
    parse,
    onEvent
  });

  const latest = current.at(-1);
  const percent = latest?.percent ?? 0;
  const phase = latest?.phase ?? "preparing";

  return { ...stream, events: current, latest, percent, phase };
}
