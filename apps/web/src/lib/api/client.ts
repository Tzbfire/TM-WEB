import { normalizeApiError } from "./errors";
import type { HttpMethod } from "./types";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

interface RequestOptions<TBody> {
  method?: HttpMethod;
  body?: TBody;
  headers?: HeadersInit;
}

export async function fetchJson<TResponse, TBody = unknown>(path: string, options: RequestOptions<TBody> = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: options.method ?? "GET",
    headers: {
      "Content-Type": "application/json",
      ...options.headers
    },
    body: options.body === undefined ? undefined : JSON.stringify(options.body)
  });

  const text = await response.text();
  const payload = text ? JSON.parse(text) : null;

  if (!response.ok) {
    throw normalizeApiError(response.status, payload);
  }

  return payload as TResponse;
}

export const apiClient = {
  get: <TResponse>(path: string, options?: RequestOptions<unknown>) => fetchJson<TResponse>(path, options),
  post: <TResponse, TBody = unknown>(path: string, body?: TBody, options: Omit<RequestOptions<TBody>, "body" | "method"> = {}) =>
    fetchJson<TResponse, TBody>(path, { ...options, method: "POST", body }),
  patch: <TResponse, TBody = unknown>(path: string, body?: TBody, options: Omit<RequestOptions<TBody>, "body" | "method"> = {}) =>
    fetchJson<TResponse, TBody>(path, { ...options, method: "PATCH", body }),
  delete: <TResponse>(path: string, options?: RequestOptions<unknown>) => fetchJson<TResponse>(path, { ...options, method: "DELETE" })
};
