import AppHeader from "../components/AppHeader.jsx";
import ChatWindow from "../components/ChatWindow.jsx";

export default function UserPage({ user, onLogout }) {
  return (
    <div className="page">
      <AppHeader active="chat" subtitle="Smart shopping assistant" />
      <div className="user-box">
        {user.picture && <img src={user.picture} alt="" referrerPolicy="no-referrer" />}
        <span>{user.email}</span>
        <button className="secondary small-button" onClick={onLogout}>Sign out</button>
      </div>
      <p className="notice">
        Prices come from a catalog snapshot and are not live. Please check the store before buying.
      </p>
      <ChatWindow key={user.sub || user.email} userId={user.sub || user.email} />
    </div>
  );
}
