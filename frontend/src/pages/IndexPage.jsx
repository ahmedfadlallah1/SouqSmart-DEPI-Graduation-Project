import { useEffect, useState } from "react";
import { fetchProducts } from "../api.js";
import AppHeader from "../components/AppHeader.jsx";
import ProductCard from "../components/ProductCard.jsx";
import { addToBasket, Basket } from "../components/Basket.jsx";

export default function IndexPage() {
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  const [category, setCategory] = useState("");
  const [minimum, setMinimum] = useState("");
  const [maximum, setMaximum] = useState("");

  useEffect(() => {
    let active = true;
    let timer;
    setError("");
    setLoading(true);
    async function load(attempt) {
      try {
        const result = await fetchProducts();
        if (active) { setProducts(result); setLoading(false); }
      } catch (problem) {
        if (!active) return;
        if (attempt < 2) timer = setTimeout(() => load(attempt + 1), 900 * (attempt + 1));
        else { setError(problem.message); setLoading(false); }
      }
    }
    load(0);
    return () => { active = false; clearTimeout(timer); };
  }, [retry]);

  const invalid = minimum !== "" && maximum !== "" && Number(minimum) > Number(maximum);
  const matches = invalid ? [] : products.filter(p => (!category || p.category === category) &&
    (!minimum || (p.price_egp != null && p.price_egp >= Number(minimum))) &&
    (!maximum || (p.price_egp != null && p.price_egp <= Number(maximum))));
  return <main className="page wide catalog-page">
    <AppHeader active="products" subtitle="Smart shopping assistant" />
    <p className="notice">Demo catalog. Unverified values are not current store prices.</p>
    <section className="catalog-intro">
      <div><h2>Browse products</h2><p>Filter prices or plan purchases across categories.</p></div>
      <a className="nav-link primary" href="#/chat">Ask the assistant</a>
    </section>
    <Basket />
    <div className="shop-controls">
      <label>Category <select value={category} onChange={e => setCategory(e.target.value)}>
        <option value="">All categories</option><option value="phones">Phones</option>
        <option value="laptops">Laptops</option><option value="headphones">Headphones</option>
      </select></label>
      <label>Min EGP <input type="number" min="0" value={minimum} onChange={e => setMinimum(e.target.value)} /></label>
      <label>Max EGP <input type="number" min="0" value={maximum} onChange={e => setMaximum(e.target.value)} /></label>
    </div>
    {loading && <p className="catalog-status" role="status">Loading products...</p>}
    {error && <div role="alert"><p className="error">{error}</p>
      <button type="button" onClick={() => setRetry(old => old + 1)}>Try again</button></div>}
    {invalid && <p role="alert">Minimum price must not exceed maximum price.</p>}
    {!loading && !error && !invalid && <><p className="catalog-count">{matches.length} matching products</p>
      <div className="cards catalog-grid">{matches.map(product =>
        <ProductCard key={product.id} product={product} onAdd={() => addToBasket(product)} />)}</div></>}
  </main>;
}
