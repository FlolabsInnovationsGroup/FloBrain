import { ShellImage } from "@/components/v2/ShellImage";

type ChatAvatarProps = {
  initials: string;
  online?: boolean;
  self?: boolean;
  size?: number;
};

/** Initials avatar with an optional online dot (decorative; pair with sr-only text). */
export function ChatAvatar({ initials, online, self, size = 32 }: ChatAvatarProps) {
  return (
    <span className="fb-v2-chat-avatar">
      <ShellImage
        src={self ? "/v2/chat/avatar-self.svg" : "/v2/chat/avatar-member.svg"}
        width={size}
        height={size}
        alt=""
      />
      <span className="fb-v2-chat-initials" aria-hidden="true">
        {initials.slice(0, 2)}
      </span>
      {online ? (
        <ShellImage className="fb-v2-chat-online" src="/v2/chat/status-online.svg" width={13} height={13} alt="" />
      ) : null}
    </span>
  );
}
