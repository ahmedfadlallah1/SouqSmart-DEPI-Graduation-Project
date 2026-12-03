# Monitoring: every chat request is saved in the request_logs table.
# The dashboard (GET /api/v1/analytics) reads the numbers back from the same table.

import json
import logging
import sqlite3
from collections import Counter

from app.database.connection import get_connection

logger = logging.getLogger(__name__)


def log_request(query_text, category, max_price, response_time_ms, cache_hit,
                compared_products, is_error=False, user=None, operation=None):
    """Save one request. A logging problem must never break the user's request."""
    user = user or {}
    connection = get_connection()
    try:
        connection.execute(
            """
            INSERT INTO request_logs
                (query_text, category, max_price, response_time_ms, cache_hit, compared_products, is_error, user_id, user_email, operation)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (query_text, category, max_price, response_time_ms,
             1 if cache_hit else 0, json.dumps(compared_products), 1 if is_error else 0,
             user.get("sub"), user.get("email"), operation or ("error" if is_error else "other")),
        )
        connection.commit()
    except sqlite3.Error as error:
        logger.error("Could not write the request log: %s", error)
    finally:
        connection.close()


def fetch_all(connection, sql):
    return [dict(row) for row in connection.execute(sql).fetchall()]


def round_or_none(number):
    return None if number is None else round(number, 1)


def get_analytics_summary():
    """Collect all the numbers shown on the dashboard."""
    connection = get_connection()
    try:
        totals = fetch_all(connection, """
            SELECT COUNT(*) AS total,
                   COALESCE(SUM(cache_hit), 0) AS cache_hits,
                   COALESCE(SUM(is_error), 0) AS errors,
                   SUM(CASE WHEN operation = 'recommend' THEN 1 ELSE 0 END) AS searches,
                   SUM(CASE WHEN operation = 'compare' THEN 1 ELSE 0 END) AS comparisons,
                   SUM(CASE WHEN operation = 'follow_up' THEN 1 ELSE 0 END) AS follow_ups,
                   COUNT(DISTINCT COALESCE(user_email, 'anonymous')) AS unique_users,
                   AVG(CASE WHEN is_error = 0 THEN response_time_ms END) AS avg_response_ms,
                   AVG(CASE WHEN cache_hit = 1 AND is_error = 0 THEN response_time_ms END) AS avg_cached_ms,
                   AVG(CASE WHEN cache_hit = 0 AND is_error = 0 THEN response_time_ms END) AS avg_uncached_ms
            FROM request_logs
        """)[0]

        requests_per_day = fetch_all(connection, """
            SELECT date(created_at) AS day, COUNT(*) AS total, SUM(cache_hit) AS cache_hits
            FROM request_logs GROUP BY day ORDER BY day DESC LIMIT 7
        """)

        top_categories = fetch_all(connection, """
            SELECT category AS name, COUNT(*) AS count FROM request_logs
            WHERE category IS NOT NULL AND is_error = 0
            GROUP BY category ORDER BY count DESC LIMIT 5
        """)

        top_queries = fetch_all(connection, """
            SELECT LOWER(TRIM(query_text)) AS name, COUNT(*) AS count FROM request_logs
            WHERE is_error = 0
            GROUP BY name ORDER BY count DESC, MAX(id) DESC LIMIT 5
        """)

        top_users = fetch_all(connection, """
            SELECT COALESCE(user_email, 'anonymous') AS name, COUNT(*) AS count
            FROM request_logs GROUP BY name ORDER BY count DESC LIMIT 5
        """)

        recent_requests = fetch_all(connection, """
            SELECT created_at, query_text, category, response_time_ms, cache_hit, is_error, user_email
            FROM request_logs ORDER BY id DESC LIMIT 10
        """)

        compared_rows = fetch_all(connection, """
            SELECT compared_products FROM request_logs
            WHERE operation = 'compare' AND compared_products != '[]' ORDER BY id DESC LIMIT 1000
        """)
    finally:
        connection.close()

    # Count how often each product appeared in a comparison.
    product_counter = Counter()
    for row in compared_rows:
        product_counter.update(json.loads(row["compared_products"]))
    most_compared = [{"name": name, "count": count} for name, count in product_counter.most_common(5)]

    total = totals["total"]
    hit_rate = round(100 * totals["cache_hits"] / total, 1) if total > 0 else 0

    return {
        "total_requests": total,
        "search_count": totals["searches"] or 0,
        "comparison_count": totals["comparisons"] or 0,
        "follow_up_count": totals["follow_ups"] or 0,
        "cache_hits": totals["cache_hits"],
        "cache_hit_rate_percent": hit_rate,
        "error_count": totals["errors"],
        "unique_users": totals["unique_users"],
        "error_rate_percent": round(100 * totals["errors"] / total, 1) if total else 0,
        "avg_response_ms": round_or_none(totals["avg_response_ms"]),
        "top_users": top_users,
        "avg_response_ms_cached": round_or_none(totals["avg_cached_ms"]),
        "avg_response_ms_uncached": round_or_none(totals["avg_uncached_ms"]),
        "requests_per_day": list(reversed(requests_per_day)),  # oldest day first
        "top_categories": top_categories,
        "top_queries": top_queries,
        "most_compared_products": most_compared,
        "recent_requests": recent_requests,
    }
