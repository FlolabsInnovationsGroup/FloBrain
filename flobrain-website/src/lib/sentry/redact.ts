const ACCESS_TOKEN = /(access_token=)[^&\s"'#]+/gi;

/**
 * LiveKit sends its token as `?access_token=` when it connects, and Sentry records
 * request URLs. This returns a copy of the value with those tokens removed.
 */
export function redactAccessTokens<T>(value: T): T {
  if (typeof value === "string") return value.replace(ACCESS_TOKEN, "$1[redacted]") as T;
  if (Array.isArray(value)) return value.map((item) => redactAccessTokens(item)) as T;
  if (value && typeof value === "object" && Object.getPrototypeOf(value) === Object.prototype) {
    return Object.fromEntries(
      Object.entries(value).map(([key, inner]) => [key, redactAccessTokens(inner)])
    ) as T;
  }
  return value;
}
