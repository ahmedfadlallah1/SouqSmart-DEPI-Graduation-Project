# SouqSmart acceptance checklist

| # | Issue from review | Change or verification needed |
| --- | --- | --- |
| 1 | Products change on follow-up | Persist the last displayed IDs; the Arabic three-phone case is covered by a regression test. |
| 2 | Cheapest becomes best value | Separate price, battery and value handling; use catalog numbers. |
| 3 | Named comparison ignores priorities | Score using the shopper's saved priorities and maximum budget. |
| 4 | Hard requirements and ranges | SQL price min/max and required ANC, tested with the structured endpoint logic. |
| 5 | No shared shopping budget | Use the browser's list to add two products from the same category, adjust quantities, remove an item, and see the remaining or excess amount. |
| 6 | Ambiguous or missing names | Ask which variant when multiple match, report missing names and show confirmed products. |
| 7 | History lost after refresh | Save history to SQLite scoped to the signed-in user and restore the selected conversation in the browser. |
| 8 | Arabic replies and visible markup | Localized catalog replies, automatic text direction and safe bold rendering. |
| 9 | Catalog fails on startup | Two automatic retries, a manual retry and category/price filters. |
| 10 | Unverified catalog | Source fields and demo labels; ten manufacturer references added. The remaining specs, retail prices and real reviews still need verification. |
| 11 | Amounts can be assigned to the wrong model | Generate the price text and the comparison rows directly from the same catalog record. |
| 12 | Unknown price and specs | Keep unknown values nullable and distinguish unknown from explicit No. |
| 13 | Index ignores important attributes | Index category-specific specs and Arabic terms, with a multilingual model. Real-world relevance still needs live evaluation. |
| 14 | Best-value score not category aware enough | Include a laptop CPU tier and shopper priorities. The CPU tier is a heuristic, not a CPU benchmark. |
| 15 | Cache serves outdated prices | Fingerprint the catalog in cache keys; a changed price is tested to cause a miss. |
| 16 | Analytics counts every turn as a search | Track search, explicit comparison, follow-up and errors separately. |
| 17 | Performance evidence wasn't repeatable | Add a multi-query benchmark with request count, hits and latency, and automate the API regression scenarios. Use the full live benchmark again when Google and Groq are configured. |

## Focused comparisons in chat

- A price comparison lists the requested models and their catalog prices in the order typed. It does not choose a winner or show the general comparison table.
- Asking for the cheapest, most expensive, highest or lowest spec uses the selection from the conversation, but takes the metric and direction from the new question. Each focused reply shows only the requested data. Tied products are all named.
- Start with a comparison of the catalog names, then ask for the biggest battery followed by the smallest, or the highest RAM. Verify that only the new answer appears, even after reloading the conversation. Prices are catalog snapshots, not live offers.
