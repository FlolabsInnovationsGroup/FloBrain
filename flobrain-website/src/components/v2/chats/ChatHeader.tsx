import type { ReactNode } from "react";

type ChatHeaderProps = {
  title: string;
  subtitle: string;
  workspace?: string;
  /** Sits between the title and the workspace pill, for example the room tabs. */
  tabs?: ReactNode;
};

export function ChatHeader({
  title,
  subtitle,
  workspace = "Private workspace",
  tabs,
}: ChatHeaderProps) {
  return (
    <header className={tabs ? "fb-v2-chat-header fb-v2-chat-header-tabs" : "fb-v2-chat-header"}>
      <div>
        <h2 className="fb-v2-chat-title">{title}</h2>
        <p className="fb-v2-chat-subtitle">{subtitle}</p>
      </div>
      {tabs}
      <span className="fb-v2-chat-pill">{workspace}</span>
    </header>
  );
}
