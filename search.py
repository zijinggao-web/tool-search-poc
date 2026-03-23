"""
BM25 tool search engine with bilingual support and intent-aware reranking.

Two enhancements over vanilla BM25:

1. Bilingual tokenizer
   Keeps English word tokens ([a-z0-9]+) AND individual Chinese characters
   ([\u4e00-\u9fff]), so queries like "查发票逾期" match Chinese keywords
   embedded in tool descriptions.

2. Action-intent reranking
   After BM25 scoring, a lightweight multiplier boosts read-oriented tools
   (get_*, list_*, search_*) when the query signals a read intent ("overdue",
   "status", "find", "查", "列表" …) and boosts write-oriented tools when the
   query signals a write intent ("create", "submit", "新建" …).
   This prevents create_invoice from outranking list_invoices on a query like
   "invoice overdue payment customer".
"""

import math
import re
from collections import Counter

from catalog import Tool


# ── Tokenizer ─────────────────────────────────────────────────────────────────

_TOKEN_RE = re.compile(r"[a-z0-9]+|[\u4e00-\u9fff]")


def _tokenize(text: str) -> list[str]:
    """
    Bilingual tokenizer: English word tokens + individual Chinese characters.
    Chinese is indexed at the character level (no external segmenter needed).
    """
    return _TOKEN_RE.findall(text.lower())


def _tool_corpus_text(tool: Tool) -> str:
    """Concatenate all searchable text from a tool definition."""
    parts = [
        tool["name"].replace("_", " "),
        tool["description"],
        tool.get("domain", ""),
    ]
    for prop_name, prop_def in tool.get("input_schema", {}).get("properties", {}).items():
        parts.append(prop_name.replace("_", " "))
        if isinstance(prop_def, dict):
            parts.append(prop_def.get("description", ""))
            for v in prop_def.get("enum", []):
                parts.append(str(v))
    return " ".join(p for p in parts if p)


# ── Intent-based reranking ────────────────────────────────────────────────────

# Signals that suggest the user wants to READ / QUERY data
_READ_SIGNALS: frozenset[str] = frozenset({
    # English
    "get", "list", "find", "search", "show", "check", "query", "lookup",
    "view", "fetch", "retrieve", "read", "report",
    "overdue", "status", "info", "history", "pending",
    # Chinese characters
    "查", "找", "看", "获", "取", "列", "搜", "询", "阅", "读",
})

# Signals that suggest the user wants to WRITE / ACT
_WRITE_SIGNALS: frozenset[str] = frozenset({
    # English
    "create", "add", "new", "make", "build",
    "update", "edit", "change", "modify", "set",
    "delete", "remove", "archive",
    "submit", "send", "post", "push",
    "deploy", "restart", "rollback", "assign", "approve", "reject",
    # Chinese characters
    "创", "建", "新", "增", "加", "改", "修", "删", "提", "发", "部", "重",
})

# Tool name prefixes that indicate read vs write action
_READ_PREFIXES: tuple[str, ...] = ("get_", "list_", "search_")
_WRITE_PREFIXES: tuple[str, ...] = (
    "create_", "update_", "delete_", "process_", "submit_",
    "deploy_", "rollback_", "restart_", "assign_", "approve_",
    "reject_", "recall_", "close_",
)


def _intent_multiplier(query_terms: frozenset[str], tool_name: str) -> float:
    """
    Return a score multiplier based on query intent vs tool action type.

    - Read query + read tool  → 1.3  (boost)
    - Read query + write tool → 0.6  (penalise)
    - Write query + write tool → 1.3  (boost)
    - Write query + read tool  → 0.8  (mild penalise)
    - Mixed or unclear intent  → 1.0  (no adjustment)
    """
    has_read = bool(query_terms & _READ_SIGNALS)
    has_write = bool(query_terms & _WRITE_SIGNALS)

    # Mixed intent: don't adjust
    if has_read and has_write:
        return 1.0
    if not has_read and not has_write:
        return 1.0

    is_read_tool = tool_name.startswith(_READ_PREFIXES)
    is_write_tool = tool_name.startswith(_WRITE_PREFIXES)

    if has_read:
        if is_read_tool:
            return 1.3
        if is_write_tool:
            return 0.6
    else:  # has_write
        if is_write_tool:
            return 1.3
        if is_read_tool:
            return 0.8

    return 1.0


# ── BM25 ──────────────────────────────────────────────────────────────────────


class BM25ToolSearch:
    """
    BM25 retrieval over a list of Tool dicts, with bilingual support and
    intent-aware reranking.

    Typical usage:
        engine = BM25ToolSearch(DEFERRED_TOOLS)
        results = engine.search("invoice overdue payment", top_k=3)
        results = engine.search("查发票逾期", top_k=3)  # Chinese also works
    """

    def __init__(self, tools: list[Tool], k1: float = 1.5, b: float = 0.75) -> None:
        self.tools = tools
        self.k1 = k1
        self.b = b
        self._corpus: list[list[str]] = [
            _tokenize(_tool_corpus_text(t)) for t in tools
        ]
        self._idf: dict[str, float] = {}
        self._avgdl: float = 0.0
        self._build_index()

    def _build_index(self) -> None:
        N = len(self._corpus)
        if N == 0:
            return
        self._avgdl = sum(len(d) for d in self._corpus) / N

        df: dict[str, int] = {}
        for doc in self._corpus:
            for term in set(doc):
                df[term] = df.get(term, 0) + 1

        # IDF (BM25+)
        for term, freq in df.items():
            self._idf[term] = math.log((N - freq + 0.5) / (freq + 0.5) + 1)

    def _score_all(self, query: str) -> list[tuple[int, float]]:
        """Compute BM25 + intent-reranked scores for every tool."""
        q_terms = _tokenize(query)
        if not q_terms:
            return []

        q_set = frozenset(q_terms)
        scores: list[tuple[int, float]] = []

        for i, doc in enumerate(self._corpus):
            dl = len(doc)
            tf_counts = Counter(doc)
            score = 0.0
            for term in q_terms:
                if term not in self._idf:
                    continue
                tf = tf_counts.get(term, 0)
                idf = self._idf[term]
                tf_norm = (tf * (self.k1 + 1)) / (
                    tf + self.k1 * (1 - self.b + self.b * dl / self._avgdl)
                )
                score += idf * tf_norm

            # Apply intent-based multiplier after BM25
            score *= _intent_multiplier(q_set, self.tools[i]["name"])
            scores.append((i, score))

        scores.sort(key=lambda x: -x[1])
        return scores

    def search(self, query: str, top_k: int = 3) -> list[Tool]:
        """Return up to top_k tools ranked by score, excluding zero-score results."""
        scores = self._score_all(query)
        return [self.tools[i] for i, s in scores[:top_k] if s > 0]

    def search_with_scores(self, query: str, top_k: int = 5) -> list[tuple[Tool, float]]:
        """Same as search() but returns (tool, score) tuples — useful for debugging."""
        scores = self._score_all(query)
        return [(self.tools[i], s) for i, s in scores[:top_k] if s > 0]
