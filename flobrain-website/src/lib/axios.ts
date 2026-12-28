/**
 * Axios instance for Flobrain API.
 * - Base URL from NEXT_PUBLIC_API_URL
 * - Request interceptor: attach JWT (Bearer) when present
 * - Use this instance for all API calls (auth + other collections)
 */

import axios from "axios";

const ACCESS_TOKEN_KEY = "flobrain_access_token";
const REFRESH_TOKEN_KEY = "flobrain_refresh_token";


function getBaseUrl(): string {
  const url = process.env.NEXT_PUBLIC_API_URL;
  return url ? url.replace(/\/$/, "") : "https://api.flobrain.ai";
}

function requestPath(url: string | undefined): string {
  if (!url) return "";
  try {
    return new URL(url, "http://local.invalid").pathname;
  } catch {
    return url;
  }
}

/** Login/register/refresh 401s are real auth failures, not expired access tokens. */
function shouldAttemptTokenRefresh(url: string | undefined): boolean {
  return !/\/api\/auth\/(signin|register|refresh)\/?$/.test(requestPath(url));
}

/**
 * The backend rotates refresh tokens: each refresh returns a new refresh token
 * and retires the old one, and using a retired one again ends the session. So
 * every 401 that arrives while a refresh is running waits for that one request
 * instead of starting its own.
 */
let refreshInFlight: Promise<string> | null = null;

async function requestNewAccessToken(): Promise<string> {
  const refreshToken = localStorage.getItem(REFRESH_TOKEN_KEY);

  if (!refreshToken) {
    throw new Error("No refresh token");
  }

  try {
    const response = await axios.post(`${getBaseUrl()}/api/auth/refresh/`, {
      refresh: refreshToken,
    });

    const newAccessToken: string = response.data.access;
    localStorage.setItem(ACCESS_TOKEN_KEY, newAccessToken);
    const newRefreshToken: unknown = response.data.refresh;
    if (typeof newRefreshToken === "string" && newRefreshToken) {
      localStorage.setItem(REFRESH_TOKEN_KEY, newRefreshToken);
    }
    return newAccessToken;
  } catch (error) {
    // Another tab may have rotated the token first: use what it stored.
    const latest = localStorage.getItem(REFRESH_TOKEN_KEY);
    const latestAccess = localStorage.getItem(ACCESS_TOKEN_KEY);
    if (latest && latest !== refreshToken && latestAccess) {
      return latestAccess;
    }
    throw error;
  }
}

async function refreshAccessToken(): Promise<string> {
  if (typeof window === "undefined") {
    throw new Error("Cannot refresh token on server");
  }

  if (!refreshInFlight) {
    refreshInFlight = requestNewAccessToken().finally(() => {
      refreshInFlight = null;
    });
  }
  return refreshInFlight;
}

export const apiClient = axios.create({
  baseURL: getBaseUrl(),
  headers: {
    "Content-Type": "application/json",
  },
});

apiClient.interceptors.request.use((config) => {
  if (typeof window === "undefined") return config;
  const token = localStorage.getItem(ACCESS_TOKEN_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});


declare module "axios" {
  export interface InternalAxiosRequestConfig {
    _retry?: boolean;
  }
}

apiClient.interceptors.response.use(
  (response) => response,

  async (error) => {
    const originalRequest = error.config;

    if (
      !originalRequest ||
      error.response?.status !== 401 ||
      originalRequest._retry ||
      !shouldAttemptTokenRefresh(originalRequest.url)
    ) {
      return Promise.reject(error);
    }

    const refreshToken =
      typeof window !== "undefined"
        ? localStorage.getItem(REFRESH_TOKEN_KEY)
        : null;

    if (!refreshToken) {
      return Promise.reject(error);
    }

    originalRequest._retry = true;

    try {
      const newToken = await refreshAccessToken();

      originalRequest.headers.Authorization =
        `Bearer ${newToken}`;

      return apiClient(originalRequest);

    } catch {
      localStorage.removeItem(ACCESS_TOKEN_KEY);
      localStorage.removeItem(REFRESH_TOKEN_KEY);

      return Promise.reject(error);
    }
  }
);

export function getApiBaseUrl(): string {
  return getBaseUrl();
}
