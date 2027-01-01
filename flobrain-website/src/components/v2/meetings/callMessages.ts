import { apiErrorStatus } from "@/lib/api/common";

/** Same values as LiveKit's MediaDeviceFailure, without importing LiveKit here. */
export type MediaFailure = "PermissionDenied" | "NotFound" | "DeviceInUse" | "Other";
export type MediaDeviceName = "microphone" | "camera";

/** Why the call stopped without the user pressing Leave. */
export type CallEndReason = "lost" | "duplicate" | "removed" | "ended";

export function tokenErrorMessage(error: unknown): string {
  switch (apiErrorStatus(error)) {
    case 401:
      return "Your session has expired. Taking you to sign in…";
    case 404:
      return "You're not invited to this meeting";
    case 503:
      return "Calls are unavailable right now";
    default:
      return "We couldn't join the call. Check your connection and try again.";
  }
}

export function mediaFailureFromError(error: unknown): MediaFailure {
  const name = error instanceof Error || error instanceof DOMException ? error.name : "";
  if (name === "NotAllowedError" || name === "PermissionDeniedError") return "PermissionDenied";
  if (name === "NotFoundError" || name === "DevicesNotFoundError") return "NotFound";
  if (name === "NotReadableError" || name === "TrackStartError") return "DeviceInUse";
  return "Other";
}

export function mediaFailureMessage(device: MediaDeviceName, failure: MediaFailure): string {
  const without = device === "microphone" ? "without a microphone" : "with your camera off";
  switch (failure) {
    case "PermissionDenied":
      return `Your browser is blocking the ${device}. Select the icon next to the address bar, allow the ${device}, then turn it on again. You can still join ${without}.`;
    case "NotFound":
      return `No ${device} found. You can still join ${without}.`;
    case "DeviceInUse":
      return `Another app is using your ${device}. Close it, then turn the ${device} on again. You can still join ${without}.`;
    default:
      return `We couldn't start your ${device}. You can still join ${without}.`;
  }
}

export const CALL_END_MESSAGES: Record<CallEndReason, string> = {
  lost: "The connection to the call was lost.",
  duplicate:
    "You joined this call from another tab or device, so it was disconnected here. Rejoin to move the call back to this tab.",
  removed: "You were removed from the call.",
  ended: "The call has ended.",
};
