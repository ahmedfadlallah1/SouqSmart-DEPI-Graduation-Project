export const chatStages = {
  sending: ["Sending your message…", "بنرسل رسالتك…"],
  understanding: ["Reading your request…", "سوقي بيفهم طلبك…"],
  catalog: ["Checking the SouqSmart catalog…", "سوقي بيفحص كتالوج SouqSmart…"],
  comparing: ["Checking the matching products…", "سوقي بيراجع المنتجات المطلوبة…"],
  recorded_offers: ["Checking recorded store offers…", "سوقي بيراجع العروض المسجّلة…"],
  web_search: ["Searching the external price source…", "سوقي بيدوّر في مصدر الأسعار الخارجي…"],
  web_verify: ["Checking exact versions and offer freshness…", "سوقي بيطابق النسخة ويراجع حداثة العروض…"],
  cached: ["Found a saved answer for this request…", "سوقي لقى إجابة محفوظة للطلب ده…"],
  reply: ["Preparing your answer…", "سوقي بيجهّز الإجابة…"],
};

export const completedChatStages = {
  web_search: ["External source searched", "اتراجع مصدر الأسعار الخارجي"],
  web_verify: ["Available offers checked", "اتراجعت العروض المتاحة"],
  understanding: ["Request read", "اتقرا الطلب"],
  catalog: ["Catalog checked", "اتراجع الكتالوج"],
  comparing: ["Matching products checked", "اتراجعت المنتجات المطلوبة"],
  recorded_offers: ["Recorded offers checked", "اتراجعت العروض المسجّلة"],
};

const interrupted = "The response was interrupted. Reopen the chat to check whether it was saved.";

export async function readChatStream(stream, onProgress) {
  const reader = stream.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    for (;;) {
      const { done, value } = await reader.read().catch(() => {throw new Error(interrupted);});
      if (done) throw new Error(interrupted);
      buffer += decoder.decode(value, {stream:true});
      // The API emits a single JSON data line per event. Process complete lines
      // only; the stream may split JSON and Arabic UTF-8 mid-character.
      let next;
      while ((next = buffer.indexOf("\n")) >= 0) {
        const line = buffer.slice(0,next).trimEnd();
        buffer = buffer.slice(next+1);
        if (!line.startsWith("data:")) continue;
        const event = JSON.parse(line.slice(5));
        if (event.type === "progress" && Object.hasOwn(chatStages, event.stage)) onProgress(event.stage);
        else if (event.type === "answer" && typeof event.answer?.reply === "string") return event.answer;
        else if (event.type === "error") throw new Error(event.detail || "Something went wrong.");
      }
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}
