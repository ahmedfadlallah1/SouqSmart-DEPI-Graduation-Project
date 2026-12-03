import { useEffect, useRef, useState } from "react";
import { sendChatMessage } from "../api.js";
import ProductCard from "./ProductCard.jsx";
import ComparisonTable from "./ComparisonTable.jsx";

const EXAMPLES = [
  "Find a phone under EGP 15,000 with a good camera and long battery life",
  "Best laptop for study under EGP 30,000",
  "Compare iPhone 15 and Samsung Galaxy S24 FE",
  "Noise cancelling headphones under EGP 5,000",
];

function newSessionId() {
  return crypto.randomUUID();
}

export default function ChatWindow() {
  const [sessionId, setSessionId] = useState(newSessionId);
  const [messages, setMessages] = useState([]);
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function send(messageText) {
    const message = messageText.trim();
    if (!message || loading) return;

    setError("");
    setText("");
    setMessages((old) => [...old, { role: "user", text: message }]);
    setLoading(true);

    try {
      const answer = await sendChatMessage(sessionId, message);
      setMessages((old) => [...old, {
        role: "assistant", text: answer.reply, products: answer.products, comparison: answer.comparison,
      }]);
    } catch (problem) {
      setError(problem.message);
    } finally {
      setLoading(false);
    }
  }

  function startNewChat() {
    setSessionId(newSessionId());
    setMessages([]);
    setError("");
  }

  return (
    <div className="chat">
      <div className="messages">
        {messages.length === 0 && (
          <div className="welcome">
            <h2>What are you looking for?</h2>
            <p>Tell me your budget and needs, and I will compare the best options for you.</p>
            <div className="examples">
              {EXAMPLES.map((example) => (
                <button key={example} onClick={() => send(example)}>{example}</button>
              ))}
            </div>
          </div>
        )}

        {messages.map((message, index) => (
          <div key={index} className={`bubble ${message.role}`}>
            <p>{message.text}</p>
            {message.products?.length > 0 && (
              <div className="cards">
                {message.products.map((product, position) => (
                  <ProductCard key={product.id} product={product} rank={position + 1} />
                ))}
              </div>
            )}
            {message.comparison && <ComparisonTable comparison={message.comparison} />}
          </div>
        ))}

        {loading && <div className="bubble assistant"><p className="thinking">Thinking...</p></div>}
        {error && <p className="error">{error}</p>}
        <div ref={bottomRef} />
      </div>

      <form className="input-row" onSubmit={(event) => { event.preventDefault(); send(text); }}>
        <input
          value={text}
          onChange={(event) => setText(event.target.value)}
          placeholder="Ask about phones, laptops or headphones..."
          maxLength={500}
        />
        <button type="submit" disabled={loading || !text.trim()}>Send</button>
        {messages.length > 0 && (
          <button type="button" className="secondary" onClick={startNewChat}>New chat</button>
        )}
      </form>
    </div>
  );
}
