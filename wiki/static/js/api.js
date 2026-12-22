export class ApiError extends Error {
  constructor(message, status, data) { super(message); this.status = status; this.data = data; }
}

export async function api(method, url, body) {
  const form = body instanceof FormData;
  let response;
  try {
    response = await fetch(url, {
      method,
      headers: { "X-Wiki": "1", ...(body && !form ? { "Content-Type": "application/json" } : {}) },
      body: form ? body : body && JSON.stringify(body),
    });
  } catch {
    throw new ApiError("Brak połączenia z wiki.", 0, {});
  }
  if (response.status === 401) { location.href = "/login"; return new Promise(() => {}); }
  if (response.status === 204) return null;
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new ApiError(data.error || `Błąd serwera (${response.status}).`, response.status, data);
  return data;
}
