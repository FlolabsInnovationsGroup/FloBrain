import { AxiosError, AxiosHeaders } from "axios";
import { describe, expect, it } from "vitest";
import { apiErrorDetail, apiErrorMessage, apiFieldErrors, fieldErrorsFromData } from "./common";

function axiosError(status: number, data: unknown) {
  const headers = new AxiosHeaders();
  return new AxiosError("Request failed", "ERR_BAD_REQUEST", { headers }, null, {
    status,
    statusText: "",
    data,
    headers,
    config: { headers },
  });
}

describe("apiErrorMessage", () => {
  it("reads {detail}", () => {
    expect(apiErrorMessage(axiosError(404, { detail: "Team not found." }))).toBe("Team not found.");
    expect(apiErrorMessage(axiosError(503, { detail: "Try later.", code: "service_unavailable" }))).toBe("Try later.");
  });

  it("reads the first field error, prefixed by its field", () => {
    expect(apiErrorMessage(axiosError(400, { email: ["Email is already in use."] }))).toBe(
      "Email: Email is already in use."
    );
    expect(apiErrorMessage(axiosError(400, { non_field_errors: ["Completed needs 100%."] }))).toBe(
      "Completed needs 100%."
    );
  });

  it("falls back by status, then to the fallback", () => {
    expect(apiErrorMessage(axiosError(403, {}))).toBe("You don't have permission to do this.");
    expect(apiErrorMessage(axiosError(404, "<html>"))).toBe("Not found.");
    expect(apiErrorMessage(axiosError(500, null), "Oops")).toBe("Oops");
    expect(apiErrorMessage(new Error("boom"))).toBe("boom");
  });
});

describe("apiFieldErrors", () => {
  it("maps each field to its first message", () => {
    expect(apiFieldErrors(axiosError(422, { email: ["Enter a valid email address."], name: ["Required."] }))).toEqual({
      email: "Enter a valid email address.",
      name: "Required.",
    });
  });

  it("ignores detail and code, and non-axios errors", () => {
    expect(apiFieldErrors(axiosError(401, { detail: "Sign in.", code: "x" }))).toEqual({});
    expect(apiFieldErrors(new Error("x"))).toEqual({});
  });
});

describe("body helpers (for fetch)", () => {
  it("apiErrorDetail reads detail or the first field error", () => {
    expect(apiErrorDetail({ detail: "Nope" })).toBe("Nope");
    expect(apiErrorDetail({ title: ["Too long."] })).toBe("Title: Too long.");
    expect(apiErrorDetail({})).toBeUndefined();
    expect(apiErrorDetail("<!doctype html>")).toBeUndefined();
  });

  it("fieldErrorsFromData skips detail", () => {
    expect(fieldErrorsFromData({ detail: "x", api_key: ["Too short"] })).toEqual({ api_key: "Too short" });
  });
});
