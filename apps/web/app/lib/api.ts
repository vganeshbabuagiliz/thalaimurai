export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}
export async function request<T>(
  path: string,
  options: {
    method?: string;
    body?: unknown;
    csrf?: string;
    headers?: Record<string, string>;
  } = {},
): Promise<T> {
  const multipart = options.body instanceof FormData;
  const response = await fetch(`/api/v1${path}`, {
    method: options.method || (options.body ? "POST" : "GET"),
    credentials: "same-origin",
    cache: "no-store",
    headers: {
      ...(options.body && !multipart
        ? { "Content-Type": "application/json" }
        : {}),
      ...(options.csrf ? { "X-CSRF-Token": options.csrf } : {}),
      ...options.headers,
    },
    body: options.body
      ? multipart
        ? (options.body as FormData)
        : JSON.stringify(options.body)
      : undefined,
  });
  const result = await response.json().catch(() => ({}));
  if (!response.ok)
    throw new ApiError(
      response.status,
      result.message ||
        "This request could not be completed. Please try again.",
    );
  return result;
}
