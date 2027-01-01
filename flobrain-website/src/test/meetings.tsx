/** Fixtures and helpers for the Flo-Meeting tests. Names and ids are made up. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { AxiosError, type AxiosResponse } from "axios";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import type { ReactNode } from "react";
import { vi } from "vitest";

import { CallSessionProvider } from "@/components/v2/meetings/CallSessionProvider";
import type {
  MeetingDetailApi,
  MeetingPreferencesApi,
  UpcomingMeetingsApi,
  WaitingRoomApi,
} from "@/lib/api/meetings";

export const AT = "2026-12-04T11:00:00+00:00";
export const AT_QUERY = `?at=${encodeURIComponent(AT)}`;

const person = (id: string, name: string) => ({ id, name, avatar_url: null });

export const MEETING: MeetingDetailApi = {
  id: "42",
  title: "UX/UI Design Meeting",
  starts_at: AT,
  ends_at: "2026-12-04T12:00:00+00:00",
  timezone: "UTC",
  host: person("host", "Mohamed A."),
  my_role: "attendee",
  invited: [
    { ...person("me", "Kendra Avery"), response_status: "accepted" },
    { ...person("dina", "Dina Tarek"), response_status: "accepted" },
  ],
  server_time: AT,
};

export const PREFERENCES: MeetingPreferencesApi = {
  microphone_id: "mic-usb",
  speaker_id: "spk-usb",
  camera_id: "cam-usb",
  mute_microphone_on_join: false,
  turn_off_video_on_join: false,
};

export const UPCOMING: UpcomingMeetingsApi = {
  results: [
    {
      id: "7",
      occurrence_start: AT,
      starts_at: AT,
      title: "Multi-Modal Perception",
      team: { id: "1", name: "Robotics", color: "#8b5cf6" },
      recurrence: { rule: "FREQ=WEEKLY;BYDAY=FR", readable: "FREQ=WEEKLY;BYDAY=FR" },
      join_url: "https://zoom.us/j/1234",
      is_live: false,
    },
  ],
  total_count: 20,
};

export const WAITING_FREE: WaitingRoomApi = {
  server_time: "2026-12-04T11:06:00+00:00",
  current_meeting: null,
  estimated_wait_minutes: 0,
  participants: [
    { id: "me", name: "Kendra Avery", initials: "KA", is_you: true },
    { id: "dina", name: "Dina Tarek", initials: "DT", is_you: false },
  ],
  invited_count: 5,
};

export const WAITING_BUSY: WaitingRoomApi = {
  ...WAITING_FREE,
  current_meeting: {
    title: "Multi-Modal Perception",
    started_at: "2026-12-04T10:30:00+00:00",
    scheduled_end_at: "2026-12-04T11:00:00+00:00",
  },
  estimated_wait_minutes: 5,
};

export const CREDENTIALS = {
  token: "secret-livekit-token",
  url: "wss://livekit.test",
  room: "flobrain-meeting-42",
};

/** The error axios throws for an HTTP status. */
export function apiError(status: number): AxiosError {
  return new AxiosError("Request failed", undefined, undefined, undefined, {
    status,
    data: { detail: "Backend detail" },
  } as AxiosResponse);
}

/** Answers by URL; a test can replace any of them, with an Error to make it fail. */
export function meetingResponses(): Record<string, unknown> {
  return {
    "/api/meetings/42/": MEETING,
    "/api/meetings/preferences/": PREFERENCES,
    "/api/meetings/upcoming/": UPCOMING,
    "/api/meetings/recordings/": {
      items: [
        { id: 3, title: "Front End Weekly", recorded_at: "2026-12-03T12:00:00+00:00", duration_seconds: 2893 },
      ],
    },
    "/api/meetings/42/waiting-room/": WAITING_FREE,
    "/api/profile/": { id: "me", fullName: "Kendra Avery", email: "kendra@example.com" },
    "/api/livekit/token/": CREDENTIALS,
  };
}

export async function answer(responses: Record<string, unknown>, url: string) {
  if (!(url in responses)) throw new Error(`No test response for ${url}`);
  const data = responses[url];
  if (data instanceof Error) throw data;
  return { data };
}

export function mockNavigation(pathname: string, at: string | null = AT) {
  const push = vi.fn();
  const replace = vi.fn();
  const router = { push, replace, back: vi.fn(), forward: vi.fn(), refresh: vi.fn(), prefetch: vi.fn() };
  vi.mocked(useRouter).mockReturnValue(router as unknown as ReturnType<typeof useRouter>);
  vi.mocked(usePathname).mockReturnValue(pathname);
  vi.mocked(useSearchParams).mockReturnValue(
    new URLSearchParams(at ? { at } : {}) as unknown as ReturnType<typeof useSearchParams>
  );
  return { push, replace };
}

export function renderMeeting(ui: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const wrap = (children: ReactNode) => (
    <QueryClientProvider client={client}>
      <CallSessionProvider>{children}</CallSessionProvider>
    </QueryClientProvider>
  );
  const view = render(wrap(ui));
  return { ...view, show: (next: ReactNode) => view.rerender(wrap(next)) };
}
