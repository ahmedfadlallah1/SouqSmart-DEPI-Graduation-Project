import { useEffect, useRef, useState } from "react";
import { fetchChatHistory, sendChatMessage } from "../api.js";
import ProductCard from "./ProductCard.jsx";
import ComparisonTable from "./ComparisonTable.jsx";
import { addToBasket, Basket } from "./Basket.jsx";

const examples = [
  "قارن أسعار Infinix Note 40 و Xiaomi Redmi Note 14 و Xiaomi Redmi 14C",
  "عايز سماعة ولازم فيها عزل ضوضاء",
  "Best laptop for study under EGP 30,000",
];

function loadSessions(key) {
  try {
    const saved = JSON.parse(localStorage.getItem(key));
    if (saved?.items?.length && saved.items.some(item => item.id === saved.active)) return saved;
  } catch { /* use a fresh conversation if storage is unavailable or invalid */ }
  const id = crypto.randomUUID();
  return { active: id, items: [{ id, label: "محادثة جديدة" }] };
}

function inlineBold(text) {
  return text.split(/(\*\*[^*\n]+\*\*)/).map((part, i) =>
    part.startsWith("**") && part.endsWith("**")
      ? <strong key={i}>{part.slice(2, -2)}</strong> : part);
}

export default function ChatWindow({ userId }) {
  const key = "souqsmart:conversations:v1:" + userId;
  const [sessions, setSessions] = useState(() => loadSessions(key));
  const [turns, setTurns] = useState([]);
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  const bottom = useRef(null);

  useEffect(() => {
    try { localStorage.setItem(key, JSON.stringify(sessions)); } catch { /* optional browser storage */ }
  }, [key, sessions]);

  useEffect(() => {
    let active = true;
    setTurns([]);
    setLoadingHistory(true);
    setError("");
    fetchChatHistory(sessions.active)
      .then(result => { if (active) setTurns(result.turns); })
      .catch(problem => { if (active) setError(problem.message); })
      .finally(() => { if (active) setLoadingHistory(false); });
    return () => { active = false; };
  }, [sessions.active, retry]);

  useEffect(() => { bottom.current?.scrollIntoView({ behavior: "smooth" }); }, [turns, loading]);

  async function send(value) {
    const message = value.trim();
    if (!message || loading || loadingHistory) return;
    setError("");
    setLoading(true);
    setText("");
    try {
      const answer = await sendChatMessage(sessions.active, message);
      setTurns(old => [...old, { message, answer }]);
      setSessions(old => ({ ...old, items: old.items.map(entry =>
        entry.id === old.active && entry.label === "محادثة جديدة"
          ? { ...entry, label: message.slice(0, 70) } : entry) }));
    } catch (problem) {
      setText(message);
      setError(problem.message);
    } finally {
      setLoading(false);
    }
  }

  function startNewChat() {
    const id = crypto.randomUUID();
    setText("");
    setSessions(old => ({ active: id, items: [{ id, label: "محادثة جديدة" }, ...old.items].slice(0, 50) }));
  }

  return <div className="chat">
    <div className="shop-controls">
      <label>المحادثة <select aria-label="المحادثة" value={sessions.active} disabled={loading}
        onChange={event => { setText(""); setSessions(old => ({ ...old, active: event.target.value })); }}>
        {sessions.items.map(x => <option key={x.id} value={x.id}>{x.label}</option>)}
      </select></label>
      <button type="button" className="secondary" onClick={startNewChat} disabled={loading}>
        محادثة جديدة
      </button>
    </div>
    <Basket />
    <div className="messages" aria-busy={loading || loadingHistory}>
      {!turns.length && !loadingHistory && !error && <div className="welcome">
        <h2>بتدور على إيه؟</h2>
        <div className="examples">{examples.map(item =>
          <button key={item} onClick={() => send(item)}>{item}</button>)}</div>
      </div>}
      {turns.map(({ message, answer }, i) => <div key={i}>
        <div className="bubble user"><p dir="auto">{message}</p></div>
        <div className="bubble assistant">
          <p dir="auto" className="chat-text">{inlineBold(answer.reply)}</p>
          {answer.presentation !== "text" && answer.products?.length > 0 && <div className="cards">
            {answer.products.map(product => <ProductCard key={product.id} product={product}
              onAdd={() => addToBasket(product)} />)}
          </div>}
          {answer.presentation !== "text" && answer.comparison && <ComparisonTable comparison={answer.comparison} />}
        </div>
      </div>)}
      {(loading || loadingHistory) && <p role="status">جاري التحميل...</p>}
      {error && <div role="alert"><p className="error">{error}</p>
        <button className="secondary" onClick={() => setRetry(old => old + 1)}>حاول تاني</button>
      </div>}
      <div ref={bottom} />
    </div>
    <form className="input-row" onSubmit={event => { event.preventDefault(); send(text); }}>
      <input value={text} onChange={event => setText(event.target.value)} dir="auto"
        placeholder="اسأل عن موبايل، لابتوب أو سماعة..." maxLength={500} />
      <button type="submit" disabled={loading || loadingHistory || !text.trim()}>إرسال</button>
    </form>
  </div>;
}
