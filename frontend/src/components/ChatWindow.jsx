import { useEffect, useRef, useState } from "react";
import { fetchChatHistory, sendChatMessage } from "../api.js";
import ProductCard from "./ProductCard.jsx";
import ComparisonTable from "./ComparisonTable.jsx";
import { addToBasket, Basket, useBasket } from "./Basket.jsx";
import { usePrefs } from "../preferences.jsx";
import { normalizeSessions, rememberTurn, resolveLegacyTitle } from "./conversationHistory.mjs";

const arabicExamples = [
  "قارن أسعار Infinix Note 40 و Xiaomi Redmi Note 14 و Xiaomi Redmi 14C",
  "عايز سماعة ولازم فيها عزل ضوضاء",
  "Best laptop for study under EGP 30,000",
];

const mobileQuery = "(max-width: 760px)";
const englishExamples = ["Compare prices of Infinix Note 40, Xiaomi Redmi Note 14 and Xiaomi Redmi 14C",
  "I need headphones with noise cancelling", "Best laptop for study under EGP 30,000"];

function readDrafts(key) {
  try {
    const saved = JSON.parse(sessionStorage.getItem(key));
    return { entries: Object.entries(saved?.drafts ?? {}).filter(([,value])=>typeof value === "string"),
      pending: typeof saved?.pending === "string" ? saved.pending : null };
  } catch { return {entries:[],pending:null}; }
}

function loadSessions(key) {
  try {
    return normalizeSessions(JSON.parse(localStorage.getItem(key)));
  } catch {
    return normalizeSessions(null);
  }
}

function Icon({ name }) {
  const paths = {
    history: <><rect x="3" y="4" width="18" height="16" rx="2" /><path d="M14 4v16M17 8h1m-1 4h1" /></>,
    pencil: <><path d="M12 5H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-7" /><path d="m16 4 4 4M9 15l1-4 8-8a1.4 1.4 0 0 1 2 0l1 1a1.4 1.4 0 0 1 0 2l-8 8z" /></>,
    chat: <path d="M21 11.5a8 8 0 0 1-8.5 8 9 9 0 0 1-3.5-.7L4 21l1.3-4.6A8 8 0 1 1 21 11.5Z" />,
    close: <path d="m6 6 12 12M18 6 6 18" />,
    send: <path d="M19.5 4.5 3 11.3l7.1 2.3 2.5 6.9zM10.1 13.6l9.4-9.1" />,
  };
  return <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name]}</svg>;
}

function inlineText(text) {
  // Isolate English model names and units without changing their stored text.
  return text.split(/([A-Za-z][A-Za-z0-9+./-]*(?:[ \t]+[A-Za-z0-9][A-Za-z0-9+./-]*)*)/g)
    .map((part, index) => index % 2 ? <bdi key={index} dir="ltr">{part}</bdi> : part);
}

function inlineBold(text) {
  return text.split(/(\*\*[^*\n]+\*\*)/).map((part, index) =>
    part.startsWith("**") && part.endsWith("**")
      ? <strong key={index}>{inlineText(part.slice(2, -2))}</strong>
      : <span key={index}>{inlineText(part)}</span>);
}

function MessageText({ value, className }) {
  return <p className={className}>{value.split("\n").map((line, i) => {
    const columns = line.split(" — ");
    const direction = /[\u0600-\u06ff]/.test(line) ? "rtl" : "auto";
    return <span className="message-line" key={i} dir={direction}>
      {columns.length === 2
        ? <><bdi dir="auto">{columns[0]}</bdi>{" — "}<bdi dir="auto">{columns[1]}</bdi></>
        : inlineBold(line)}
    </span>;
  })}</p>;
}

export default function ChatWindow({ userId, focusComposer }) {
  const { t, ar, issue, date } = usePrefs();
  const newTitle = t("New chat","محادثة جديدة");
  const historyTitle = t("Chat history","سجل المحادثات");
  const examples = ar ? arabicExamples : englishExamples;
  const basket = useBasket();
  const key = "souqsmart:conversations:v1:" + userId;
  const draftKey = key + ":drafts";
  const [savedDrafts] = useState(() => readDrafts(draftKey));
  const [sessions, setSessions] = useState(() => loadSessions(key));
  const [threadId, setThreadId] = useState(() => savedDrafts.pending ?? sessions.active ?? crypto.randomUUID());
  const [turns, setTurns] = useState([]);
  const [text, setText] = useState(() => new Map(savedDrafts.entries).get(threadId) ?? "");
  const [loading, setLoading] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(() => sessions.items.some(item=>item.id===threadId));
  const [error, setError] = useState(null);
  const [retry, setRetry] = useState(0);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [mobile, setMobile] = useState(() => matchMedia(mobileQuery).matches);
  const toggle = useRef(null);
  const sidebar = useRef(null);
  const writer = useRef(null);
  useEffect(() => {
    if (!focusComposer) return;
    const frame = requestAnimationFrame(() => writer.current?.focus());
    return () => cancelAnimationFrame(frame);
  }, [focusComposer]);
  const feed = useRef(null);
  const drafts = useRef(new Map(savedDrafts.entries));
  const unsaved = useRef(savedDrafts.pending ?? (sessions.active ? null : threadId));
  const sending = useRef(false);
  const unknownIds = sessions.items.filter(item => !item.label).map(item => item.id).join("\n");

  useEffect(() => {
    try { localStorage.setItem(key, JSON.stringify(sessions)); } catch { /* optional browser storage */ }
  }, [key, sessions]);

  useEffect(() => {
    const media = matchMedia(mobileQuery);
    const update = () => setMobile(media.matches);
    media.addEventListener("change", update);
    return () => media.removeEventListener("change", update);
  }, []);

  useEffect(() => {
    if (!historyOpen || !unknownIds) return;
    let live = true;
    async function resolveTitles() {
      const ids = unknownIds.split("\n");
      const results = [];
      // Only old entries missing titles require requests. Keep the request fan-out small.
      for (let i = 0; live && i < ids.length; i += 4) {
        const group = await Promise.allSettled(ids.slice(i, i + 4).map(async id => {
          const { turns } = await fetchChatHistory(id);
          return [id, turns[0]?.message];
        }));
        results.push(...group.filter(item => item.status === "fulfilled").map(item => item.value));
      }
      if (live) setSessions(old => {
        const items = results.reduce((list, [id, message]) => resolveLegacyTitle(list, id, message), old.items);
        return items === old.items ? old : { ...old, active: items.some(item => item.id === old.active) ? old.active : null, items };
      });
    }
    resolveTitles();
    return () => { live = false; };
  }, [historyOpen, unknownIds]);

  useEffect(() => {
    if (unsaved.current === threadId) return;
    let live = true;
    fetchChatHistory(threadId)
      .then(result => { if (live) setTurns(result.turns); })
      .catch(problem => { if (live) setError({ message: problem.message, history: true }); })
      .finally(() => { if (live) setLoadingHistory(false); });
    return () => { live = false; };
  }, [threadId, retry]);

  useEffect(() => {
    if (feed.current) feed.current.scrollTop = feed.current.scrollHeight;
  }, [turns, loading, loadingHistory]);

  useEffect(() => {
    if (!historyOpen) return;
    if (mobile) sidebar.current?.querySelector(".drawer-close")?.focus();
    function handleKey(event) {
      if (event.key === "Escape") {
        event.preventDefault();
        setHistoryOpen(false);
        requestAnimationFrame(() => toggle.current?.focus());
      }
      if (event.key === "Tab" && mobile) {
        const stops = [...(sidebar.current?.querySelectorAll("button:not(:disabled)") ?? [])];
        if (!stops.length) return;
        const first = stops[0], last = stops.at(-1);
        if ((event.shiftKey && (document.activeElement === first || !sidebar.current.contains(document.activeElement)))
            || (!event.shiftKey && document.activeElement === last)) {
          event.preventDefault();
          (event.shiftKey ? last : first).focus();
        }
      }
    }
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [historyOpen, mobile]);

  function closeHistory() {
    setHistoryOpen(false);
    requestAnimationFrame(() => toggle.current?.focus());
  }

  function saveDrafts(activeId) {
    try { sessionStorage.setItem(draftKey, JSON.stringify({ drafts:Object.fromEntries(drafts.current),
      pending: unsaved.current === activeId ? activeId : null })); } catch { /* optional storage */ }
  }

  function changeText(value) {
    setText(value);
    if (value) drafts.current.set(threadId, value);
    else drafts.current.delete(threadId);
    saveDrafts(threadId);
  }

  function selectThread(id) {
    if (sending.current) return;
    if (id !== threadId) {
      setTurns([]);
      setError(null);
      setLoadingHistory(true);
      setThreadId(id);
      setText(drafts.current.get(id) ?? "");
      saveDrafts(id);
      setSessions(old => ({ ...old, active: id }));
    }
    if (mobile) closeHistory();
  }

  function startNewChat() {
    if (sending.current) return;
    // Reuse the current blank draft when clicked again, without creating any history entry.
    if (threadId !== unsaved.current || text) {
      if (unsaved.current) drafts.current.delete(unsaved.current);
      const id = crypto.randomUUID();
      unsaved.current = id;
      setThreadId(id);
      setTurns([]);
      setText("");
      saveDrafts(id);
      setError(null);
      setLoadingHistory(false);
    }
    if (mobile) setHistoryOpen(false);
    requestAnimationFrame(() => writer.current?.focus());
  }

  async function send(value) {
    const message = value.trim();
    if (!message || sending.current || loadingHistory || error?.history) return;
    sending.current = true;
    setError(null);
    setLoading(true);
    changeText("");
    try {
      const answer = await sendChatMessage(threadId, message);
      setTurns(old => [...old, { message, answer }]);
      if (unsaved.current === threadId) unsaved.current = null;
      saveDrafts(threadId);
      setSessions(old => ({ active: threadId, items: rememberTurn(old.items, threadId, turns[0]?.message || message) }));
    } catch (problem) {
      changeText(message);
      setError({ message: problem.message, history: false });
    } finally {
      sending.current = false;
      setLoading(false);
      requestAnimationFrame(() => writer.current?.focus());
    }
  }

  const selected = sessions.items.find(item => item.id === threadId);

  return <section className="chat-shell" aria-label={t("SouqSmart chat","شات SouqSmart")}>
    {historyOpen && mobile && <button type="button" className="history-backdrop" aria-label={t("Close history","إغلاق السجل")}
      tabIndex={-1} onClick={closeHistory} />}
    {historyOpen && <aside id="souqsmart-history" className="chat-sidebar" ref={sidebar}
      role={mobile ? "dialog" : undefined} aria-modal={mobile ? "true" : undefined} aria-labelledby="history-heading">
      <div className="sidebar-head">
        <h3 id="history-heading">{historyTitle}</h3>
        {mobile && <button type="button" className="chat-icon drawer-close" title={t("Close history","إغلاق السجل")}
          aria-label={t("Close history","إغلاق السجل")} onClick={closeHistory}><Icon name="close" /></button>}
      </div>
      <button type="button" className="sidebar-new" disabled={loading} onClick={startNewChat}>
        <Icon name="pencil" />{newTitle}
      </button>
      <ul className="history-list" aria-label={t("Saved conversations","المحادثات المحفوظة")}>
        {sessions.items.filter(item => item.label).map(item => <li key={item.id}>
          <button type="button" className="history-entry" title={item.label} disabled={loading}
            aria-current={item.id === threadId ? "true" : undefined} onClick={() => selectThread(item.id)}>
            <Icon name="chat" /><span dir="auto">{item.label}</span>
          </button>
        </li>)}
      </ul>
      {!sessions.items.some(item => item.label) && <p className="history-empty">
        {unknownIds ? t("Loading titles…","جاري تحميل العناوين…") : t("No chats yet.","مفيش محادثات محفوظة لسه.")}
      </p>}
    </aside>}
    <div className="chat" inert={mobile && historyOpen ? "" : undefined}>
      <div className="chat-header">
        <div className="chat-actions">
          <button type="button" ref={toggle} className="chat-icon history-toggle" title={historyTitle}
            aria-label={historyTitle} aria-expanded={historyOpen} aria-controls={historyOpen ? "souqsmart-history" : undefined}
            onClick={() => setHistoryOpen(open => !open)}><Icon name="history" /></button>
          {!historyOpen && <button type="button" className="chat-icon quick-new" title={newTitle}
            aria-label={newTitle} disabled={loading} onClick={startNewChat}><Icon name="pencil" /></button>}
        </div>
        <div className="chat-heading">
          <h2>{t("Shopping assistant","مساعد التسوّق")}</h2>
          <p dir="auto" title={selected?.label || newTitle}>{selected?.label || newTitle}</p>
        </div>
      </div>
      <div className="chat-basket"><Basket /></div>
      <div className="messages" ref={feed} aria-label={t("Messages","رسائل المحادثة")} aria-busy={loading || loadingHistory}>
        {!turns.length && !loadingHistory && !error && <div className="welcome">
          <div className="welcome-icon"><Icon name="chat" /></div>
          <h3>{t("What are you shopping for?","بتدور على إيه؟")}</h3>
          <p>{t("Ask about a product, compare specs, or set a budget.","اسأل عن منتج، قارن المواصفات، أو حدّد ميزانيتك.")}</p>
          <div className="examples">{examples.map(item =>
            <button key={item} dir="auto" disabled={loading} onClick={() => send(item)}>{inlineText(item)}</button>)}</div>
        </div>}
        <div className="chat-turns">
          {turns.map(({ message, answer }, index) => <div key={index} className="chat-turn">
            <div className="bubble user"><MessageText value={message} className="chat-text" /></div>
            <div className="bubble assistant">
              <MessageText value={answer.reply} className="chat-text" />
              {answer.price_sources?.some(source => source.url?.startsWith("https://")) && <ul className="chat-price-sources" aria-label={t("Price sources","مصادر الأسعار")}>
                {answer.price_sources.filter(source => source.url?.startsWith("https://")).map(source =>
                  <li key={source.name + source.url}>
                    <a href={source.url} target="_blank" rel="noopener noreferrer">
                      <bdi>{source.name}</bdi>{source.store && <> · <bdi>{source.store}</bdi></>}
                      {source.checked_on && <> · <bdi>{date(source.checked_on)}</bdi></>}
                    </a>
                  </li>)}
              </ul>}

              {answer.presentation !== "text" && answer.products?.length > 0 && <div className="cards">
                {answer.products.map(product => <ProductCard key={product.id} product={product}
                  selectedId={basket.items.find(item=>item.category===product.category)?.id} onAdd={() => addToBasket(product)} />)}
              </div>}
              {answer.presentation !== "text" && answer.comparison && <div>
                <ComparisonTable comparison={answer.comparison} />
              </div>}
            </div>
          </div>)}
        </div>
        {(loading || loadingHistory) && <p className="thinking" role="status">
          {loadingHistory ? t("Loading chat…","جاري تحميل المحادثة…") : t("Preparing a reply…","ثواني بنجهّز الرد…")}
        </p>}
        {error && <div role="alert"><p className="error" dir="auto">{issue(error.message)}</p>
          {error.history && <button type="button" className="secondary" onClick={() => {
            setError(null);
            setLoadingHistory(true);
            setRetry(old => old + 1);
          }}>{t("Try again","حاول تاني")}</button>}
        </div>}
      </div>
      <form className="input-row" onSubmit={event => { event.preventDefault(); send(text); }}>
        <textarea ref={writer} rows={1} value={text} onChange={event => changeText(event.target.value)} dir="auto"
          aria-label={t("Your message","رسالتك")} placeholder={t("Ask about a phone, laptop or headphones…","اسأل عن موبايل، لابتوب أو سماعة…")} maxLength={500} readOnly={loading}
          onKeyDown={event => {
            if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault();
              send(text);
            }
          }} />
        <button type="submit" disabled={loading || loadingHistory || error?.history || !text.trim()}>
          <Icon name="send" /><span>{t("Send","إرسال")}</span>
        </button>
      </form>
    </div>
  </section>;
}
