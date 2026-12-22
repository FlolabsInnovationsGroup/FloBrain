import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { TYPING_IDLE_MS, TYPING_SEND_INTERVAL_MS, useTypingNotifier } from "./useTypingNotifier";

beforeEach(() => {
  vi.useFakeTimers();
});

afterEach(() => {
  vi.useRealTimers();
});

function setup(result = true) {
  const send = vi.fn((active: boolean) => {
    void active;
    return result;
  });
  const hook = renderHook(() => useTypingNotifier(send));
  return { send, hook };
}

describe("useTypingNotifier", () => {
  it("sends start once per interval while typing", () => {
    const { send, hook } = setup();
    act(() => hook.result.current.onInput());
    act(() => hook.result.current.onInput());
    expect(send.mock.calls).toEqual([[true]]);
    act(() => vi.advanceTimersByTime(TYPING_SEND_INTERVAL_MS - 500));
    act(() => hook.result.current.onInput());
    act(() => vi.advanceTimersByTime(500));
    act(() => hook.result.current.onInput());
    expect(send.mock.calls).toEqual([[true], [true]]);
  });

  it("sends stop after idle", () => {
    const { send, hook } = setup();
    act(() => hook.result.current.onInput());
    act(() => vi.advanceTimersByTime(TYPING_IDLE_MS - 1));
    expect(send).toHaveBeenCalledTimes(1);
    act(() => vi.advanceTimersByTime(1));
    expect(send.mock.calls).toEqual([[true], [false]]);
  });

  it("stops immediately on stop() and once only", () => {
    const { send, hook } = setup();
    act(() => hook.result.current.onInput());
    act(() => hook.result.current.stop());
    act(() => hook.result.current.stop());
    act(() => vi.advanceTimersByTime(TYPING_IDLE_MS * 2));
    expect(send.mock.calls).toEqual([[true], [false]]);
    // The next keystroke starts again right away.
    act(() => hook.result.current.onInput());
    expect(send.mock.calls).toEqual([[true], [false], [true]]);
  });

  it("sends stop on unmount, and nothing if never started", () => {
    const first = setup();
    act(() => first.hook.result.current.onInput());
    first.hook.unmount();
    expect(first.send.mock.calls).toEqual([[true], [false]]);
    const second = setup();
    second.hook.unmount();
    expect(second.send).not.toHaveBeenCalled();
  });

  it("retries start on the next keystroke when the socket was down", () => {
    const { send, hook } = setup(false);
    act(() => hook.result.current.onInput());
    act(() => hook.result.current.onInput());
    expect(send.mock.calls).toEqual([[true], [true]]);
    act(() => vi.advanceTimersByTime(TYPING_IDLE_MS));
    // Nothing went out, so there is nothing to stop.
    expect(send).toHaveBeenCalledTimes(2);
  });
});
