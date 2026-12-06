import LiveOffers from "./LiveOffers.jsx";
import MerchantMark from "./MerchantMark.jsx";
import ChatHistoryResizer, { useHistoryWidth } from "./ChatHistoryResizer.jsx";
import ChatMessage, { SouqiChatAvatar } from "./ChatMessage.jsx";
import { chatStages, completedChatStages } from "../chatProgress.mjs";
import "../styles/chat-progress.css";
import "../styles/chat-price-sources.css";
import { useEffect, useRef, useState } from "react";
import { deleteChatSession, fetchChatHistory, fetchChatSessions, importChatSessions, sendChatMessage, updateChatSession } from "../api.js";
import { ConversationDialog, ConversationRow } from "./ConversationActions.jsx";
import StoreOfferLink from "./StoreOfferLink.jsx";
import ProductCard from "./ProductCard.jsx";
import ComparisonTable from "./ComparisonTable.jsx";
import { addToBasket, Basket, useBasket } from "./Basket.jsx";
import { usePrefs } from "../preferences.jsx";
import { normalizeSessions, rememberTurn, sortConversations } from "./conversationHistory.mjs";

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
    const stored = JSON.parse(localStorage.getItem(key));
    const normalized = normalizeSessions(stored);
    return { ...normalized, active:typeof stored?.active==="string" && stored.active ? stored.active : normalized.active };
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

function marketResults(answer) {
  if (Array.isArray(answer.external_searches) && answer.external_searches.length) {
    return answer.external_searches;
  }
  return answer.external_search ? [answer.external_search] : [];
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

export default function ChatWindow({ userId, user, focusComposer }) {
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
  const [submitted, setSubmitted] = useState("");
  const [progress, setProgress] = useState([]);
  const latestStage = progress.at(-1);
  const [loadingHistory, setLoadingHistory] = useState(() => sessions.items.some(item=>item.id===threadId));
  const [error, setError] = useState(null);
  const [retry, setRetry] = useState(0);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [archiveOpen, setArchiveOpen] = useState(false);
  const [actionId, setActionId] = useState(null);
  const [dialog, setDialog] = useState(null);
  const [actionPending, setActionPending] = useState(false);
  const [actionError, setActionError] = useState(null);
  const [listError, setListError] = useState(null);
  const [listReady, setListReady] = useState(false);
  const [listRetry, setListRetry] = useState(0);
  const [initialLocal] = useState(() => sessions.items);
  const selectedRef = useRef(threadId);
  selectedRef.current = threadId;
  const [mobile, setMobile] = useState(() => matchMedia(mobileQuery).matches);
  const shell = useRef(null);
  const historySize = useHistoryWidth(shell);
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
  const mutationLock = useRef(false);
  const syncEpoch = useRef(0);

  useEffect(() => {
    if (!listReady) return;
    try { localStorage.setItem(key, JSON.stringify({active:sessions.active,items:[]})); } catch { /* optional browser storage */ }
  }, [key, listReady, sessions.active]);

  useEffect(() => {
    let live = true;
    setListError(null);
    async function load() {
      try {
        // Upload only previous same-account index entries; the server resolves their owned histories.
        if (initialLocal.length) {
          for (let i=0;i<initialLocal.length;i+=100) {
            const items = initialLocal.slice(i,i+100).map(({id,label,updated_at}, position)=>({
              id,label:label.slice(0,200),
              // Pre-timestamp browsers stored their known newest-first sequence only.
              updated_at:updated_at || new Date((initialLocal.length-i-position)*1000).toISOString(),
            }));
            await importChatSessions(items);
            if (!live) return;
          }
        }
        const {items} = await fetchChatSessions();
        if (!live) return;
        const current = selectedRef.current;
        const fallback = items.find(item=>!item.archived)?.id ?? null;
        const selected = items.some(item=>item.id===current) ? current : fallback;
        setSessions({active:selected, items});
        if (savedDrafts.pending !== current && selected !== current) {
          if (!selected) resetThread();
          else {
            unsaved.current = null;
            setThreadId(selected);
            setTurns([]);
            setText(drafts.current.get(selected) ?? "");
            setError(null);
            setLoadingHistory(true);
          }
        }
        setListReady(true);
      } catch(problem) {
        if (live) setListError(problem.message);
      }
    }
    load();
    return () => { live = false; syncEpoch.current++; };
  }, [initialLocal, listRetry]);

  useEffect(() => {
    const media = matchMedia(mobileQuery);
    const update = () => setMobile(media.matches);
    media.addEventListener("change", update);
    return () => media.removeEventListener("change", update);
  }, []);

  useEffect(() => {
    if (!listReady || unsaved.current === threadId) return;
    let live = true;
    fetchChatHistory(threadId)
      .then(result => { if (live) setTurns(result.turns); })
      .catch(problem => { if (live) setError({ message: problem.message, history: true }); })
      .finally(() => { if (live) setLoadingHistory(false); });
    return () => { live = false; };
  }, [threadId, retry, listReady]);

  useEffect(() => {
    if (feed.current) feed.current.scrollTop = feed.current.scrollHeight;
  }, [turns, loading, loadingHistory, latestStage]);

  useEffect(() => {
    if (!historyOpen) return;
    if (mobile) sidebar.current?.querySelector(".drawer-close")?.focus();
    function handleKey(event) {
      if (document.querySelector(".history-dialog[open]")) return;
      if (event.key === "Escape" && !event.defaultPrevented) {
        event.preventDefault();
        setHistoryOpen(false);
        setActionId(null);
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

  useEffect(() => {
    if (!actionId) return;
    const closeOutside = event => {
      if (!event.target.closest?.(".history-row")) setActionId(null);
    };
    document.addEventListener("pointerdown", closeOutside);
    return () => document.removeEventListener("pointerdown", closeOutside);
  }, [actionId]);

  function closeHistory() {
    setHistoryOpen(false);
    setActionId(null);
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
    if (sending.current || !listReady) return;
    setActionId(null);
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

  function resetThread() {
    if (unsaved.current) drafts.current.delete(unsaved.current);
    const id = crypto.randomUUID();
    unsaved.current = id;
    selectedRef.current = id;
    setThreadId(id);
    setTurns([]);
    setText("");
    saveDrafts(id);
    setError(null);
    setLoadingHistory(false);
  }

  function startNewChat() {
    if (sending.current || !listReady) return;
    if (threadId !== unsaved.current || text) resetThread();
    setActionId(null);
    if (mobile) setHistoryOpen(false);
    requestAnimationFrame(() => writer.current?.focus());
  }

  async function applyAction(kind, item, title) {
    if (mutationLock.current || (kind === "delete" && sending.current && selectedRef.current === item.id)) return;
    mutationLock.current = true;
    syncEpoch.current++;
    setActionPending(true);
    setActionError(null);
    try {
      if (kind === "delete") {
        await deleteChatSession(item.id);
        drafts.current.delete(item.id);
        const wasOpen = selectedRef.current === item.id;
        setSessions(old => ({active:old.active===item.id?null:old.active,items:old.items.filter(entry=>entry.id!==item.id)}));
        if (wasOpen) {
          resetThread();
          if (mobile) setHistoryOpen(false);
          requestAnimationFrame(()=>writer.current?.focus());
        } else saveDrafts(selectedRef.current);
      } else {
        const changes = kind === "rename" ? {title} : kind === "pin" ? {pinned:!item.pinned} : {archived:kind === "archive"};
        const result = await updateChatSession(item.id, changes);
        setSessions(old => ({ ...old, items:old.items.map(entry=>entry.id===item.id?result:entry) }));
      }
      setDialog(null);
    } catch(problem) { setActionError(problem.message); }
    finally { setActionPending(false); mutationLock.current = false; }
  }

  function chooseAction(kind, item) {
    setActionId(null);
    setActionError(null);
    if (kind === "rename" || kind === "delete") setDialog({kind,item});
    else applyAction(kind,item);
  }

  async function send(value) {
    const message = value.trim();
    if (!message || !listReady || sending.current || loadingHistory || error?.history || (mutationLock.current && dialog?.kind === "delete" && dialog.item.id === threadId)) return;
    sending.current = true;
    setError(null);
    setLoading(true);
    setSubmitted(message);
    setProgress(["sending"]);
    changeText("");
    try {
      const answer = await sendChatMessage(threadId, message, stage => {
        setProgress(previous=>previous.includes(stage) ? previous : [...previous, stage]);
      });
      setTurns(old => [...old, { message, answer }]);
      if (unsaved.current === threadId) unsaved.current = null;
      saveDrafts(threadId);
      setSessions(old => ({ active: threadId, items: rememberTurn(old.items, threadId, turns[0]?.message || message)
        .map(item=>item.id===threadId?{...item,updated_at:new Date().toISOString()}:item) }));
      const stamp = ++syncEpoch.current;
      fetchChatSessions().then(({items}) => {
        if (!mutationLock.current && syncEpoch.current === stamp) setSessions(old=>({...old,items}));
      }).catch(()=>{});
    } catch (problem) {
      changeText(message);
      setError({ message: problem.message, history: false });
    } finally {
      sending.current = false;
      setLoading(false);
      setSubmitted("");
      setProgress([]);
      requestAnimationFrame(() => writer.current?.focus());
    }
  }

  const selected = sessions.items.find(item => item.id === threadId);
  const ordered = sortConversations(sessions.items.filter(item=>item.label));
  const unarchived = ordered.filter(item=>!item.archived);
  const archived = ordered.filter(item=>item.archived);
  function rows(list) {
    return list.map(item=><ConversationRow key={item.id} item={item} active={item.id===threadId}
      busy={loading} locked={!listReady || actionPending} expanded={actionId===item.id}
      onToggle={setActionId} onOpen={()=>selectThread(item.id)} onAction={chooseAction}/>);
  }

  return <section className="chat-shell" ref={shell} style={{"--chat-history-width": historySize.width + "px"}} aria-label={t("SouqSmart chat","شات SouqSmart")}>
    {dialog && <ConversationDialog action={dialog} pending={actionPending} error={actionError}
      onClose={()=>{setDialog(null);setActionError(null);}}
      onConfirm={value=>applyAction(dialog.kind,dialog.item,value)} />}
    {historyOpen && mobile && <button type="button" className="history-backdrop" aria-label={t("Close history","إغلاق السجل")}
      tabIndex={-1} onClick={closeHistory} />}
    {historyOpen && <aside id="souqsmart-history" className="chat-sidebar" ref={sidebar}
      role={mobile ? "dialog" : undefined} aria-modal={mobile ? "true" : undefined} aria-labelledby="history-heading">
      <div className="sidebar-head">
        <h3 id="history-heading">{historyTitle}</h3>
        {mobile && <button type="button" className="chat-icon drawer-close" title={t("Close history","إغلاق السجل")}
          aria-label={t("Close history","إغلاق السجل")} onClick={closeHistory}><Icon name="close" /></button>}
      </div>
      <button type="button" className="sidebar-new" disabled={loading || !listReady} onClick={startNewChat}>
        <Icon name="pencil" />{newTitle}
      </button>
      <div className="history-scroll">
        {listError && <div className="history-empty" role="alert">
          <p>{issue(listError)}</p><button type="button" className="secondary" onClick={()=>setListRetry(n=>n+1)}>{t("Try again","حاول تاني")}</button>
        </div>}
        {actionError&&!dialog && <p className="history-empty error" role="alert">{issue(actionError)}</p>}
        <ul className="history-list" aria-label={t("Saved conversations","المحادثات المحفوظة")}>
          {rows(unarchived)}
        </ul>
        {!unarchived.length && <p className="history-empty">
          {!listReady&&!listError ? t("Loading history.","جاري تحميل السجل.") : t("No chats here.","مفيش محادثات هنا.")}
        </p>}
        <div className="history-archive">
          <button type="button" className="history-archive-toggle" aria-expanded={archiveOpen}
            aria-controls={archiveOpen?"souqsmart-archived":undefined} onClick={()=>{setActionId(null);setArchiveOpen(open=>!open);}}>
            {t("Archived conversations","المحادثات المؤرشفة")}
            <span aria-hidden="true">{archiveOpen?"▾":"›"}</span>
          </button>
          {archiveOpen && <ul id="souqsmart-archived" className="history-list" aria-label={t("Archived conversations","المحادثات المؤرشفة")}>
            {archived.length?rows(archived):<li className="history-empty">{t("No archived conversations.","مفيش محادثات مؤرشفة.")}</li>}
          </ul>}
        </div>
      </div>
    </aside>}
    {historyOpen && !mobile && <ChatHistoryResizer {...historySize} />}
    <div className="chat" inert={mobile && historyOpen ? "" : undefined}>
      <div className="chat-header">
        <div className="chat-actions">
          <button type="button" ref={toggle} className="chat-icon history-toggle" title={historyTitle}
            aria-label={historyTitle} aria-expanded={historyOpen} aria-controls={historyOpen ? "souqsmart-history" : undefined}
            onClick={() => {if (historyOpen) closeHistory(); else setHistoryOpen(true);}}><Icon name="history" /></button>
          {!historyOpen && <button type="button" className="chat-icon quick-new" title={newTitle}
            aria-label={newTitle} disabled={loading || !listReady} onClick={startNewChat}><Icon name="pencil" /></button>}
        </div>
        <div className="chat-heading">
          <h2>{t("Shopping assistant","مساعد التسوّق")}</h2>
          <p dir="auto" title={selected?.label || newTitle}>{selected?.label || newTitle}</p>
        </div>
      </div>
      <div className="chat-basket"><Basket /></div>
      <div className="messages" ref={feed} aria-label={t("Messages","رسائل المحادثة")} aria-busy={loadingHistory}>
        {!turns.length && !loading && !loadingHistory && !error && <div className="welcome">
          <div className="welcome-icon"><SouqiChatAvatar /></div>
          <h3>{t("What are you shopping for?","بتدور على إيه؟")}</h3>
          <p>{t("Ask about a product, compare specs, or set a budget.","اسأل عن منتج، قارن المواصفات، أو حدّد ميزانيتك.")}</p>
          <div className="examples">{examples.map(item =>
            <button key={item} dir="auto" disabled={loading} onClick={() => send(item)}>{inlineText(item)}</button>)}</div>
        </div>}
        <div className="chat-turns">
          {turns.map(({ message, answer }, index) => <div key={index} className="chat-turn">
            <ChatMessage role="user" user={user}><MessageText value={message} className="chat-text" /></ChatMessage>
            <ChatMessage role="assistant">
              <MessageText value={answer.reply} className="chat-text" />
              {answer.price_sources?.some(source => source.url?.startsWith("https://")) && <section className="chat-catalog-evidence"
                aria-label={t("Recorded catalog prices","أسعار مسجّلة في الكتالوج")}>
                <p className="chat-catalog-evidence-label">
                  <strong>{t("From the catalog","من الكتالوج")}</strong>
                  <small>{t("Recorded, not live","سعر مسجّل، مش لحظي")}</small>
                </p>
                <ul className="chat-price-sources">
                  {answer.price_sources.filter(source => source.url?.startsWith("https://")).map(source =>
                    <li key={source.name + source.url}>
                      <span className="chat-catalog-store">{source.store && <MerchantMark store={source.store} href={source.url} compact />}<span><bdi>{source.name}</bdi>{source.store && <> · <bdi>{source.store}</bdi></>}</span></span>
                      {typeof source.checked_on === "string" && source.checked_on && <small className="chat-catalog-evidence-date">
                        {t("Last checked:","آخر تحقق:")} <bdi>{date(source.checked_on, source.checked_on.includes("T"))}
                          {source.checked_on.includes("T") && " UTC"}</bdi>
                      </small>}
                      <StoreOfferLink productId={source.product_id} offerId={source.offer_id} url={source.url} model={source.name || source.product_name || source.product} variant={source.variant} placement="chat" compact />
                    </li>)}
                </ul>
              </section>}
              {marketResults(answer).map((search, position) => <LiveOffers key={position} search={search}
                onChoose={send} busy={loading || loadingHistory} />)}

              {answer.presentation !== "text" && (answer.products?.length > 0 || answer.comparison) &&
                <div className="chat-catalog-details">
                  <p className="chat-catalog-evidence-label"><strong>{t("From the catalog","من الكتالوج")}</strong></p>
                  {answer.products?.length > 0 && <div className="cards">
                    {answer.products.map(product => <ProductCard key={product.id} product={product} placement="chat"
                      inPlan={basket.items.some(item => item.id === Number(product.id))} onAdd={() => addToBasket(product)} />)}
                  </div>}
                  {answer.comparison && <ComparisonTable comparison={answer.comparison} />}
                </div>}
            </ChatMessage>
          </div>)}
          {loading && submitted && <div className="chat-turn">
            <ChatMessage role="user" user={user}><MessageText value={submitted} className="chat-text" /></ChatMessage>
            <ChatMessage role="assistant">
              <div className="chat-progress">
                <div className="chat-progress-live" role="status">
                  <span className="chat-progress-dots" aria-hidden="true"><i /><i /><i /></span>
                  <span>{latestStage ? t(...chatStages[latestStage]) : t(...chatStages.sending)}</span>
                </div>
                {progress.length > 2 && <ol className="chat-progress-past" aria-label={t("Completed steps","الخطوات اللي خلصت")}>
                  {progress.slice(1,-1).filter(stage => completedChatStages[stage]).slice(-2).map(stage => <li key={stage}>{t(...completedChatStages[stage])}</li>)}
                </ol>}
              </div>
            </ChatMessage>
          </div>}
        </div>
        {loadingHistory && <p className="thinking" role="status">{t("Loading chat…","جاري تحميل المحادثة…")}</p>}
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
        <button type="submit" disabled={!listReady || loading || loadingHistory || error?.history || !text.trim()}>
          <Icon name="send" /><span>{t("Send","إرسال")}</span>
        </button>
      </form>
    </div>
  </section>;
}
