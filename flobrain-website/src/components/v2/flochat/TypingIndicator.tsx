import type { ChatTypingUser } from "@/hooks/useChatSocket";

/** "Ana is typing…", "Ana and Ben are typing…", "Ana, Ben and 2 others are typing…". */
export function typingText(users: ChatTypingUser[]): string {
  const names = users.map((u) => u.name);
  if (names.length === 0) return "";
  if (names.length === 1) return `${names[0]} is typing…`;
  if (names.length === 2) return `${names[0]} and ${names[1]} are typing…`;
  if (names.length === 3) return `${names[0]}, ${names[1]} and ${names[2]} are typing…`;
  return `${names[0]}, ${names[1]} and ${names.length - 2} others are typing…`;
}

export function TypingIndicator({ users }: { users: ChatTypingUser[] }) {
  // The live region stays mounted so screen readers announce changes.
  return (
    <p className="fb-flochat-typing" aria-live="polite">
      {typingText(users)}
    </p>
  );
}
