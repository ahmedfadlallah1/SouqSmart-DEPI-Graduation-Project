import ChatWindow from "../components/ChatWindow.jsx";
import { usePrefs } from "../preferences.jsx";

export default function UserPage({ user, focusComposer }) {
  const { t } = usePrefs();
  return <main className="page chat-page">
    <div className="catalog-disclaimer">{t("Catalog prices · Not live offers","أسعار الكتالوج · مش أسعار لحظية")}</div>
    <ChatWindow key={user.sub||user.email} userId={user.sub||user.email} user={user} focusComposer={focusComposer} />
  </main>;
}
