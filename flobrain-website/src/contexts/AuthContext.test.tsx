import { act, render, screen, waitFor } from "@testing-library/react";
import { QueryClientProvider, useQuery } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";
import { rewardsKeys } from "@/lib/api/rewards";
import { getQueryClient } from "@/lib/query-client";

import { AuthProvider, useAuth } from "./AuthContext";

vi.mock("@/lib/api", () => ({
  api: { signIn: vi.fn(), signOut: vi.fn(), register: vi.fn() },
}));

let auth: ReturnType<typeof useAuth>;
/** Stands in for the server: whose wallet it returns depends on the stored token. */
const fetchWallet = vi.fn(async () => `wallet of ${localStorage.getItem("flobrain_access_token")}`);

function Wallet() {
  auth = useAuth();
  const { data } = useQuery({ queryKey: rewardsKeys.floCash, queryFn: fetchWallet });
  return <p>{data ?? "loading"}</p>;
}

function signedInAs(name: string) {
  localStorage.setItem("flobrain_access_token", name);
  localStorage.setItem("flobrain_refresh_token", `${name}-refresh`);
  localStorage.setItem("flobrain_user_id", name);
}

async function showWalletOfAda() {
  signedInAs("ada");
  render(
    <QueryClientProvider client={getQueryClient()}>
      <AuthProvider>
        <Wallet />
      </AuthProvider>
    </QueryClientProvider>
  );
  await screen.findByText("wallet of ada");
  // Recognitions were opened earlier and are only in the cache now.
  getQueryClient().setQueryData(rewardsKeys.recognitions, "recognitions of ada");
}

const cachedRecognitions = () => getQueryClient().getQueryData(rewardsKeys.recognitions);
const session = {
  status: 200,
  data: { access_token: "ben", refresh_token: "ben-refresh", userId: "ben" },
};

describe("AuthContext: private data", () => {
  beforeEach(() => {
    getQueryClient().clear();
    localStorage.clear();
    fetchWallet.mockClear();
    vi.mocked(api.signOut).mockReset().mockResolvedValue({ status: 200 });
  });

  it("hides it on logout without waiting for the server", async () => {
    let answer = () => {};
    vi.mocked(api.signOut).mockReturnValue(
      new Promise((resolve) => {
        answer = () => resolve({ status: 200 });
      })
    );
    await showWalletOfAda();

    let done = Promise.resolve();
    act(() => {
      done = auth.logout();
    });
    expect(await screen.findByText("loading")).toBeInTheDocument();
    expect(cachedRecognitions()).toBeUndefined();
    // The server needs the token to end the session, so it is still there.
    expect(localStorage.getItem("flobrain_access_token")).toBe("ada");

    // Something cached while the server was answering goes too.
    getQueryClient().setQueryData(rewardsKeys.recognitions, "late answer");
    await act(async () => {
      answer();
      await done;
    });
    expect(cachedRecognitions()).toBeUndefined();
    expect(localStorage.getItem("flobrain_access_token")).toBeNull();
  });

  it.each(["login", "register"] as const)("replaces it on %s as someone else", async (method) => {
    vi.mocked(api.signIn).mockResolvedValue(session);
    vi.mocked(api.register).mockResolvedValue(session);
    await showWalletOfAda();

    await act(async () => {
      if (method === "login") await auth.login("ben@example.test", "x");
      else await auth.register({ name: "Ben", email: "ben@example.test", password: "x" });
    });

    expect(await screen.findByText("wallet of ben")).toBeInTheDocument();
    expect(cachedRecognitions()).toBeUndefined();
  });

  it("replaces it when another tab switches account", async () => {
    await showWalletOfAda();

    signedInAs("ben");
    act(() => {
      window.dispatchEvent(new StorageEvent("storage", { key: "flobrain_user_id" }));
    });

    expect(await screen.findByText("wallet of ben")).toBeInTheDocument();
    expect(cachedRecognitions()).toBeUndefined();
    await waitFor(() => expect(auth.userId).toBe("ben"));
  });

  it("keeps it when another tab only refreshes its token", async () => {
    await showWalletOfAda();
    act(() => {
      window.dispatchEvent(new StorageEvent("storage", { key: "flobrain_access_token" }));
    });
    expect(screen.getByText("wallet of ada")).toBeInTheDocument();
    expect(cachedRecognitions()).toBe("recognitions of ada");
  });

  it("ignores the previous user's answer when it arrives after a switch", async () => {
    vi.mocked(api.signIn).mockResolvedValue(session);
    await showWalletOfAda();
    let lateAnswer = (_: string) => {};
    fetchWallet.mockReturnValueOnce(
      new Promise((resolve) => {
        lateAnswer = resolve;
      })
    );
    act(() => void getQueryClient().refetchQueries({ queryKey: rewardsKeys.floCash }));

    await act(async () => {
      await auth.login("ben@example.test", "x");
    });
    await screen.findByText("wallet of ben");
    await act(async () => lateAnswer("late wallet of ada"));

    expect(screen.getByText("wallet of ben")).toBeInTheDocument();
  });
});
