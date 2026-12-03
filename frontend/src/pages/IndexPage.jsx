import { useEffect, useState } from "react";
import { fetchProducts } from "../api.js";
import AppHeader from "../components/AppHeader.jsx";
import ProductCard from "../components/ProductCard.jsx";

export default function IndexPage() {
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;

    fetchProducts()
      .then((catalog) => {
        if (active) setProducts(catalog);
      })
      .catch((problem) => {
        if (active) setError(problem.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  return (
    <main className="page wide catalog-page">
      <AppHeader active="products" subtitle="Smart shopping assistant" />
      <p className="notice">
        Prices come from a catalog snapshot and are not live. Please check the store before buying.
      </p>

      <section className="catalog-intro">
        <div>
          <h2>Browse products</h2>
          <p>Explore the catalog, or ask the assistant to find the right option for you.</p>
        </div>
        <a className="nav-link primary" href="#/chat">Ask the assistant</a>
      </section>

      {loading && <p className="catalog-status" role="status">Loading products...</p>}
      {error && <p className="error" role="alert">{error}</p>}
      {!loading && !error && products.length === 0 && (
        <p className="catalog-status">No products are available right now.</p>
      )}

      {!loading && !error && products.length > 0 && (
        <>
          <p className="catalog-count">{products.length} products</p>
          <div className="cards catalog-grid">
            {products.map((product) => (
              <ProductCard key={product.id} product={product} />
            ))}
          </div>
        </>
      )}
    </main>
  );
}
