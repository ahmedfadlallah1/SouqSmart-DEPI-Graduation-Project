export default function Icon({ name, size = 22 }) {
  const icons = {
    logo: <><path d="M4 8h16l-1 12H5z"/><path d="M8 8V6a4 4 0 0 1 8 0v2m-5 5 2 2 3-4"/></>,
    phone: <><rect x="7" y="2.5" width="10" height="19" rx="2"/><path d="M10 5h4m-3 13h2"/></>,
    laptop: <><rect x="4" y="4" width="16" height="12" rx="2"/><path d="m4 16-2 4h20l-2-4M10 18h4"/></>,
    headphones: <><path d="M3 13v-2a9 9 0 1 1 18 0v2"/><rect x="3" y="12" width="5" height="8" rx="2"/><rect x="16" y="12" width="5" height="8" rx="2"/></>,
    chat: <path d="M21 11.5a9 9 0 0 1-9.5 9 9 9 0 0 1-3.5-.8L3 21l1.4-4.8A9 9 0 1 1 21 11.5Z"/>,
    sun: <><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/></>,
    moon: <path d="M20.7 14a8.8 8.8 0 0 1-10.8-10A9 9 0 1 0 20.7 14Z"/>,
    camera: <><path d="M4 7h4l2-3h4l2 3h4a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V8a1 1 0 0 1 1-1z"/><circle cx="12" cy="13" r="3"/></>,
    person: <><circle cx="12" cy="8" r="3"/><path d="M5 21v-1a7 7 0 0 1 14 0v1"/></>,
    basket: <><path d="M3 10h18l-2 10H5ZM8 10l4-6 4 6m-6 4v3m4-3v3"/></>,
    heart: <path d="M20.8 5.5a5.1 5.1 0 0 0-7.2 0L12 7.1l-1.6-1.6a5.1 5.1 0 0 0-7.2 7.2l1.6 1.6L12 21l7.2-6.7 1.6-1.6a5.1 5.1 0 0 0 0-7.2Z"/>,
    heartFilled: <path fill="currentColor" d="M20.8 5.5a5.1 5.1 0 0 0-7.2 0L12 7.1l-1.6-1.6a5.1 5.1 0 0 0-7.2 7.2l1.6 1.6L12 21l7.2-6.7 1.6-1.6a5.1 5.1 0 0 0 0-7.2Z"/>,
    cart: <><path d="M2 3h3l3 12h11l3-9H6"/><circle cx="9" cy="20" r="1"/><circle cx="18" cy="20" r="1"/></>,
    orders: <><path d="M4 8l2-4h12l2 4v12H4zM4 8h16M10 12h4"/></>,
    minus: <path d="M5 12h14"/>,
    trash: <><path d="M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7"/></>,
    plus: <path d="M12 5v14M5 12h14"/>,
    swap: <path d="M4 7h15l-4-4m5 14H5l4 4"/>,
    refresh: <><path d="M20 10a8 8 0 1 0 0 5m0-11v6h-6"/></>,
    chart: <path d="M4 3v17h17M8 16v-4m5 4V8m5 8v-5"/>,
  };
  return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">{icons[name] ?? icons.logo}</svg>;
}
