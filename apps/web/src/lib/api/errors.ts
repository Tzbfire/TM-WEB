export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly details?: unknown
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export function normalizeApiError(status: number, payload: unknown): ApiError {
  if (payload && typeof payload === "object" && "message" in payload) {
    return new ApiError(String((payload as { message: unknown }).message), status, payload);
  }

  return new ApiError(`请求失败，HTTP 状态码 ${status}`, status, payload);
}
