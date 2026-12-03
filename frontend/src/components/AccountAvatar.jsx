import { useState } from "react";
import Icon from "./Icon.jsx";

export default function AccountAvatar({ user, large = false }) {
  const [failed, setFailed] = useState("");
  const googlePicture = typeof user?.picture === "string" && /^https:\/\//i.test(user.picture) ? user.picture : "";
  const src = user?.avatar || googlePicture;
  const initial = Array.from(user?.name?.trim() || "")[0]?.toLocaleUpperCase();
  return <span aria-hidden="true" className={"account-avatar" + (large ? " account-avatar-large" : "")}>
    {src && src !== failed ? <img src={src} alt="" referrerPolicy="no-referrer" onError={() => setFailed(src)} />
      : initial ? <span>{initial}</span> : <Icon name="person" size={large ? 32 : 19} />}
  </span>;
}
