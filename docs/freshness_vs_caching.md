# Data freshness vs. caching

**The trade-off.** Calling the AI is slow (seconds) and costs money. A cache answers a repeated
question in a few milliseconds. But a cached answer is a copy: if a price changes in the catalog,
the copy is still old until it expires.

**What SouqSmart does**
- Prices live only in SQLite. The AI never invents them, and a safety check replaces any answer
  that contains a price that is not in the catalog.
- Cached answers expire after `CACHE_TTL_SECONDS` (default 600 s = 10 minutes).
- Only the FIRST message of a conversation is cached. Follow-ups depend on the earlier chat.
- Every answer includes the catalog's `last_updated` date and says "not live prices".
- If Redis is down, the app still works, only slower.

**Choosing the TTL.** The catalog is a snapshot that changes rarely, so 10 minutes is a safe
default. If prices were updated every hour, use a shorter TTL (e.g. 60 s). If they change once
a day, a longer one (e.g. 1 hour) saves more AI calls. After editing catalog.csv, re-run the seed
and clear Redis (`redis-cli flushall`) so users do not see old answers.

**Measured results (fill in after running `python scripts/measure_cache.py` with a real API key)**

| | Average response time |
|---|---|
| Not cached | 16168.2 ms  |
| Cached | 67.1 ms  |
