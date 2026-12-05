import ChatWindow from "../components/ChatWindow.jsx";
import { usePrefs } from "../preferences.jsx";

export default function UserPage({ user, focusComposer }) {
  const { t } = usePrefs();
  return <main className="page chat-page">
    <div className="catalog-disclaimer">{t("Prices are labelled by source: catalog records or store offers.","هتلاقي مصدر كل سعر في الرد: من الكتالوج أو من عروض المتاجر.")}</div>
    <ChatWindow key={user.sub||user.email} userId={user.sub||user.email} user={user} focusComposer={focusComposer} />
  </main>;
}
