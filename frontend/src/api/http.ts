export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers ?? {});
  if (
    options.body &&
    !(options.body instanceof FormData) &&
    !headers.has("Content-Type")
  ) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(path, {
    ...options,
    credentials: "same-origin",
    headers,
  });

  if (response.status === 204) {
    return undefined as T;
  }

  const contentType = response.headers.get("content-type") ?? "";
  if (!response.ok) {
    let code = "HTTP_ERROR";
    let message = "请求失败，请稍后重试";
    if (contentType.includes("application/json")) {
      try {
        const body = await response.json();
        code = typeof body?.code === "string" ? body.code : code;
        message = typeof body?.message === "string" ? body.message : message;
      } catch {
        // Never expose a raw upstream response body to the UI.
      }
    }
    throw new ApiError(response.status, code, message);
  }

  if (contentType.includes("application/json")) {
    return (await response.json()) as T;
  }
  return undefined as T;
}
