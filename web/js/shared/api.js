export class NetworkError extends Error {}

export class ApiError extends Error {
  constructor(status, code, message) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export async function request(method, path, body, timeoutMs = 6000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let response;
  let data;
  try {
    response = await fetch(path, {
      method,
      signal: controller.signal,
      headers: body ? { "Content-Type": "application/json" } : {},
      body: body ? JSON.stringify(body) : undefined,
    });
    data = await response.json();
  } catch (error) {
    throw new NetworkError("Sin conexión con la barra.");
  } finally {
    clearTimeout(timer);
  }
  if (!response.ok) {
    throw new ApiError(response.status, data.error?.code, data.error?.message || "Error del servidor.");
  }
  return data;
}

export async function loadCatalog(retryMs = 2000) {
  for (;;) {
    try {
      return await request("GET", "/api/catalog");
    } catch (error) {
      await new Promise((resolve) => setTimeout(resolve, retryMs));
    }
  }
}
