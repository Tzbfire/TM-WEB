"use client";

import * as React from "react";

export type EventSourceStatus = "idle" | "connecting" | "open" | "closed" | "error";

interface UseEventSourceOptions<TEvent> {
  url?: string;
  enabled?: boolean;
  parse: (data: string) => TEvent;
  onEvent?: (event: TEvent) => void;
}

export function useEventSource<TEvent>({ url, enabled = true, parse, onEvent }: UseEventSourceOptions<TEvent>) {
  const [status, setStatus] = React.useState<EventSourceStatus>("idle");
  const [events, setEvents] = React.useState<TEvent[]>([]);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!enabled || !url) {
      setStatus("idle");
      return;
    }

    setStatus("connecting");
    const source = new EventSource(url, { withCredentials: true });

    source.onopen = () => {
      setStatus("open");
      setError(null);
    };

    source.onmessage = (message) => {
      try {
        const event = parse(message.data);
        setEvents((current) => [...current, event].slice(-500));
        onEvent?.(event);
      } catch (err) {
        setStatus("error");
        setError(err instanceof Error ? err.message : "事件解析失败");
      }
    };

    source.onerror = () => {
      setStatus("error");
      setError("事件流连接异常，浏览器将尝试重连");
    };

    return () => {
      source.close();
      setStatus("closed");
    };
  }, [enabled, onEvent, parse, url]);

  return { status, events, error };
}
