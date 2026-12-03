const LINKS = [
  { page: "products", label: "Products", href: "#/" },
  { page: "chat", label: "Chat", href: "#/chat" },
  { page: "dashboard", label: "Dashboard", href: "#/admin" },
];

export default function AppHeader({ active, title = "SouqSmart", subtitle }) {
  return (
    <header className="site-header">
      <div className="site-brand">
        <h1>{title}</h1>
        {subtitle && <span>{subtitle}</span>}
      </div>
      <nav className="site-nav" aria-label="Main navigation">
        {LINKS.map((link) => (
          <a
            key={link.page}
            className={active === link.page ? "nav-link active" : "nav-link"}
            href={link.href}
            aria-current={active === link.page ? "page" : undefined}
          >
            {link.label}
          </a>
        ))}
      </nav>
    </header>
  );
}
