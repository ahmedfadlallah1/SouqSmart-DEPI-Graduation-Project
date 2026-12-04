import { useEffect, useId, useRef, useState } from "react";
import { usePrefs } from "../preferences.jsx";

function Glyph({kind}) {
  const paths = {
    more: <><circle cx="5" cy="12" r="1.5"/><circle cx="12" cy="12" r="1.5"/><circle cx="19" cy="12" r="1.5"/></>,
    pin: <path d="m16 3 5 5-3 1-3 4v3l-1 1-3-3-6 6m6-6-4-4 1-1h3l4-3 1-3Z"/>,
    rename: <path d="m14 5 5 5M5 19l1-5 9-9 2-2 4 4-2 2-9 9-5 1Z"/>,
    archive: <><rect x="4" y="4" width="16" height="4" rx="1"/><path d="M5 8v11h14V8m-9 5h4"/></>,
    unarchive: <><path d="M5 12v7h14v-7h-4m-6 0H5m7 4V4m-4 4 4-4 4 4"/></>,
    delete: <><path d="M4 7h16M8 7V4h8v3m2 0-1 13H7L6 7m4 4v5m4-5v5"/></>,
    chat: <path d="M21 11.5a8 8 0 0 1-8.5 8 9 9 0 0 1-3.5-.7L4 21l1.3-4.6A8 8 0 1 1 21 11.5Z"/>,
  };
  return <svg width="18" height="18" viewBox="0 0 24 24" fill={kind==="more"?"currentColor":"none"}
    stroke="currentColor" strokeWidth={kind==="more"?"0":"1.6"} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[kind]}</svg>;
}

export function ConversationRow({ item, active, busy, locked, expanded, onToggle, onOpen, onAction }) {
  const { t } = usePrefs();
  const trigger = useRef(null);
  const options = useRef(null);
  const menuId = useId();
  const actions = [
    ["pin", item.pinned ? t("Unpin", "إلغاء التثبيت") : t("Pin", "تثبيت")],
    ["rename", t("Rename", "إعادة تسمية")],
    [item.archived ? "unarchive" : "archive", item.archived ? t("Unarchive", "استعادة") : t("Archive", "أرشفة")],
    ["delete", t("Delete", "حذف")],
  ];
  useEffect(() => {
    if (!expanded) return;
    const frame = requestAnimationFrame(() => {
      options.current?.querySelector("[role=menuitem]:not(:disabled)")?.focus({preventScroll:true});
      options.current?.scrollIntoView({block:"nearest"});
    });
    return () => cancelAnimationFrame(frame);
  }, [expanded]);
  function navigate(event) {
    const stops = [...(options.current?.querySelectorAll("[role=menuitem]:not(:disabled)") ?? [])];
    const i = stops.indexOf(document.activeElement);
    if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      onToggle(null);
      trigger.current?.focus();
    } else if (stops.length && ["ArrowDown","ArrowUp","Home","End"].includes(event.key)) {
      event.preventDefault();
      const target = event.key === "Home" ? 0 : event.key === "End" ? stops.length - 1 :
        event.key === "ArrowDown" ? (i + 1) % stops.length : (i - 1 + stops.length) % stops.length;
      stops[target].focus();
    }
  }
  return <li className="history-row">
    <div className="history-row-line">
      <button type="button" className="history-entry" title={item.label} disabled={busy}
        aria-current={active ? "true" : undefined} onClick={onOpen}>
        <Glyph kind={item.pinned?"pin":"chat"}/><span dir="auto">{item.label}</span>
        {item.pinned && <span className="history-sr">{t("Pinned","مثبّت")}</span>}
      </button>
      <button type="button" ref={trigger} className="history-more" title={t("Conversation actions","إجراءات المحادثة")}
        aria-label={t("Actions for","إجراءات محادثة") + " " + item.label}
        aria-expanded={expanded} aria-haspopup="menu" aria-controls={expanded?menuId:undefined}
        onClick={()=>onToggle(expanded?null:item.id)}
        onKeyDown={event=>{if(event.key==="ArrowDown"){event.preventDefault();onToggle(item.id);}}}>
        <Glyph kind="more"/>
      </button>
    </div>
    {expanded && <div id={menuId} className="history-menu" role="menu" aria-label={t("Conversation actions","إجراءات المحادثة")}
      ref={options} onKeyDown={navigate}>
      {actions.map(([kind,label]) => <button type="button" role="menuitem" key={kind}
        disabled={locked || (kind==="delete" && active && busy)}
        className={kind==="delete"?"history-danger":undefined}
        onClick={() => { trigger.current?.focus(); onAction(kind,item); }}>
        <Glyph kind={kind}/>{label}
      </button>)}
    </div>}
  </li>;
}

export function ConversationDialog({ action, pending, error, onClose, onConfirm }) {
  const { t, issue } = usePrefs();
  const ref = useRef(null);
  const name = useRef(null);
  const cancel = useRef(null);
  const id = useId();
  const [title, setTitle] = useState(action.item.label);
  const rename = action.kind === "rename";
  useEffect(() => {
    if (typeof ref.current?.showModal === "function") ref.current.showModal();
    (rename ? name.current : cancel.current)?.focus({preventScroll:true});
    if (rename) name.current?.select();
  }, [rename]);
  const dialogTitle = rename ? t("Rename conversation","إعادة تسمية المحادثة") : t("Delete conversation?","حذف المحادثة؟");
  return <dialog ref={ref} className="history-dialog" aria-labelledby={id} onCancel={event=>{
    event.preventDefault();
    if (!pending) onClose();
  }} onKeyDown={event=>{
    if(event.key==="Escape") {
      event.preventDefault();
      event.stopPropagation();
      if (!pending) onClose();
    }
  }}>
    <form onSubmit={event=>{event.preventDefault();if(!pending && (!rename || title.trim()))onConfirm(title.trim());}}>
      <h3 id={id}>{dialogTitle}</h3>
      {rename ? <label>{t("Conversation name","اسم المحادثة")}
        <input ref={name} dir="auto" value={title} required maxLength={120}
          onChange={event=>setTitle(event.target.value)} disabled={pending}/>
      </label> : <p>{t("Permanently delete the conversation","تحذف محادثة")} ‹<bdi>{action.item.label}</bdi>›{t("?"," نهائيًا؟")}</p>}
      {error && <p role="alert" className="error">{issue(error)}</p>}
      <div className="history-dialog-buttons">
        <button type="button" className="secondary" ref={cancel} onClick={onClose} disabled={pending}>{t("Cancel","إلغاء")}</button>
        <button type="submit" className={rename?undefined:"history-delete-confirm"}
          disabled={pending || (rename&&!title.trim())}>{rename?t("Save","حفظ"):t("Delete","حذف")}</button>
      </div>
    </form>
  </dialog>;
}
