// Every call to the backend goes through this file.
// The address comes from VITE_API_URL: .env.development for `npm run dev`, a build argument in Docker.
export const API_URL = (import.meta.env.VITE_API_URL ?? "").replace(/\/$/, "");

const TOKEN_KEY = "filingiq_token";
let onUnauthorized = () => {};

export const getToken = () => sessionStorage.getItem(TOKEN_KEY);
export const setToken = (token) =>
  token ? sessionStorage.setItem(TOKEN_KEY, token) : sessionStorage.removeItem(TOKEN_KEY);
export const setUnauthorizedHandler = (handler) => {
  onUnauthorized = handler;
};

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

// Every backend error looks like { error, message, request_id, details }.
async function errorMessage(response) {
  try {
    const { message, details = [], request_id: id } = await response.json();
    if (details.length) return `${message}: ${details.join("; ")}`;
    return response.status >= 500 ? `${message}. Request ID: ${id}` : message;
  } catch {
    return `Request failed (${response.status})`; // not from our API, for example a proxy page
  }
}

async function send(path, options = {}) {
  if (!API_URL) throw new ApiError("VITE_API_URL is not set. See frontend/.env.example.", 0);
  const token = getToken();
  const headers = { ...options.headers };
  if (token) headers.Authorization = `Bearer ${token}`;
  let response;
  try {
    response = await fetch(API_URL + path, { ...options, headers });
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new ApiError("Cannot reach the server. Check that the backend is running.", 0);
  }
  if (!response.ok) {
    if (response.status === 401 && token) onUnauthorized();
    throw new ApiError(await errorMessage(response), response.status);
  }
  return response;
}

const json = (method, path, body) =>
  send(path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  }).then((r) => r.json());

export const get = (path, signal) => send(path, { signal }).then((r) => r.json());
export const post = (path, body) => json("POST", path, body);
export const put = (path, body) => json("PUT", path, body);

export async function login(username, password) {
  const response = await send("/auth/login", {
    method: "POST",
    body: new URLSearchParams({ username, password }),
  });
  setToken((await response.json()).access_token);
}

export async function downloadCsv(ciks) {
  const query = ciks?.length ? `?ciks=${ciks.join(",")}` : "";
  const blob = await (await send(`/ratios/export${query}`)).blob();
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "filingiq_ratios.csv";
  link.click();
  URL.revokeObjectURL(link.href);
}
