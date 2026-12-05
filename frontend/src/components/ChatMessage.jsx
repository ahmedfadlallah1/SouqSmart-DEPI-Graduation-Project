import { useId } from "react";
import AccountAvatar from "./AccountAvatar.jsx";
import { usePrefs } from "../preferences.jsx";
import "../styles/chat-message.css";

export function SouqiChatAvatar() {
  return <span className="chat-souqi-avatar" aria-hidden="true">
    <svg viewBox="0 0 64 64" focusable="false">
      <path d="M32 18v-6" stroke="#74baff" strokeWidth="3" strokeLinecap="round" />
      <circle cx="32" cy="10" r="3.5" fill="#8ed5ff" />
      <rect x="9" y="27" width="8" height="16" rx="4" fill="#6aa4ff" />
      <rect x="47" y="27" width="8" height="16" rx="4" fill="#6aa4ff" />
      <rect x="12" y="17" width="40" height="35" rx="13" fill="#e9f4ff" stroke="#74baff" strokeWidth="1.5" />
      <rect x="17" y="22" width="30" height="25" rx="8" fill="#122c53" />
      <path d="M22 33q3-5 6 0m8 0q3-5 6 0m-13 6q3 3 6 0"
        fill="none" stroke="#9de0ff" strokeWidth="2.15" strokeLinecap="round" />
    </svg>
  </span>;
}

export default function ChatMessage({ role, user, children, id, className = "" }) {
  const { t } = usePrefs();
  const labelId = useId();
  const own = role === "user";
  const name = user?.display_name?.trim() || user?.name?.trim();
  const author = own ? name || t("You", "أنت") : t("Souqi", "سوقي");
  return <div id={id} className={`chat-message chat-message--${own ? "user" : "assistant"} ${className}`.trim()}
    role="group" aria-labelledby={labelId}>
    {own ? <AccountAvatar user={name ? { ...user, name } : user} /> : <SouqiChatAvatar />}
    <div className="chat-message-body">
      <div id={labelId} className="chat-message-author"><bdi>{author}</bdi></div>
      {children}
    </div>
  </div>;
}
