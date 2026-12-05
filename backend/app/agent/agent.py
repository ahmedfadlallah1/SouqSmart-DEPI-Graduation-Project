
#   START -> understand -> (recommend) -> search  -> answer -> END
#                       -> (compare)   -> compare -> answer -> END
#                       -> (other)     -> END        (greetings, or a question for the user)

import copy
from typing import Callable, TypedDict

from langgraph.graph import END, START, StateGraph

from app.agent import live_offers, market_context
from app.agent.memory import get_session, save_turn
from app.agent.nodes import (compare_named_products, search_catalog, understand_request,
                             write_answer)
from app.agent.store_quotes import store_quote
from app.cache import get_cached, make_cache_key, save_cached


class AgentState(TypedDict, total=False):
    user_message: str
    history: list
    preferences: dict
    intent: str
    reply: str
    product_names: list
    product_ids: list
    metric: str | None
    focused_queries: list[dict]
    preserve_product_scope: bool
    operation: str
    presentation: str
    purchase_only: bool
    products: list
    comparison: dict | None
    search_message: str
    catalog_last_updated: str | None
    price_sources: list
    progress: Callable[[str], None]
    external_search: dict
    external_searches: list[dict]


def choose_next_step(state):
    if state["intent"] == "recommend":
        return "search"
    if state["intent"] in ("compare", "follow_up"):
        return "compare"
    return "finish"


def build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("understand", understand_request)
    graph.add_node("search", search_catalog)
    graph.add_node("compare", compare_named_products)
    graph.add_node("answer", write_answer)

    graph.add_edge(START, "understand")
    graph.add_conditional_edges(
        "understand", choose_next_step,
        {"search": "search", "compare": "compare", "finish": END},
    )
    graph.add_edge("search", "answer")
    graph.add_edge("compare", "answer")
    graph.add_edge("answer", END)
    return graph.compile()


_graph = None


def get_graph():
    global _graph
    if _graph is None:
        _graph = build_graph()
    return _graph


def run_agent(session_id, message, *, owner=None, progress=None):
    """Run the workflow for one message and remember the conversation."""
    session = get_session(session_id)

    final_state = get_graph().invoke({
        "user_message": message,
        **({"progress": progress} if progress else {}),
        "history": list(session["history"]),
        "product_ids": list(session["product_ids"]),
        "preferences": copy.deepcopy(session["preferences"]), #any changes made by the agent should not affect the saved preferences until the end
    })

    result = {
        "reply": final_state["reply"],
        "intent": final_state["intent"],
        "products": final_state.get("products", []),
        "comparison": final_state.get("comparison"),
        "presentation": final_state.get("presentation", "rich"),
        "preferences": final_state["preferences"],
        "catalog_last_updated": final_state.get("catalog_last_updated"),
        "price_sources": final_state.get("price_sources", []),
    }
    for field in ("external_search", "external_searches"):
        if final_state.get(field):
            result[field] = final_state[field]
    save_turn(session_id, message, result, owner=owner,
              preserve_product_scope=final_state.get("preserve_product_scope", False))
    market_context.remember(session_id, result.get("external_searches") or
                            ([result["external_search"]] if result.get("external_search") else []))
    return result


def answer_message(session_id, message, *, owner=None, progress=None):
    """Answer a message, using the cache when possible. Returns (result, came_from_cache).

    Only the FIRST message of a conversation is cached. Later messages depend on what was
    said before ("make it Samsung only"), so the same text can need a different answer."""
    if progress:
        progress("understanding")
    session = get_session(session_id)
    follow_up = (market_context.alternatives_from_market(message, session)
                 or market_context.recall(session_id, message, session))
    if follow_up:
        if progress:
            progress("reply")
        save_turn(session_id, message, follow_up, owner=owner,
                  preserve_product_scope=bool(follow_up.get("market_follow_up")))
        return follow_up, False
    explicit_market = live_offers.explicitly_external(message)
    quote = None if explicit_market else store_quote(message, session, progress=progress)
    if quote is not None:
        if progress:
            progress("reply")
        save_turn(session_id, message, quote, owner=owner)
        return quote, False

    cache_key = make_cache_key(message) if len(session["history"]) == 0 and not explicit_market else None

    if cache_key:
        cached_result = get_cached(cache_key)
        if cached_result:
            if progress:
                progress("cached")
            save_turn(session_id, message, cached_result, owner=owner)
            return cached_result, True

    result = run_agent(session_id, message, owner=owner, progress=progress)
    if cache_key and not (result.get("external_search") or result.get("external_searches")):
        save_cached(cache_key, result)
    return result, False
