"""
Two agent implementations for the Tool Search POC.

FullAgent
    Registers ALL 45 tools at the start of every conversation.
    Baseline: maximum context cost, no discovery overhead.

DeferredAgent
    Registers only the 3 HOT tools + the tool_search meta-tool.
    Discovers domain-specific tools on demand via BM25 search.
    Pattern: client-side tool_search (compatible with current Claude API).

Both agents use simulated tool execution — no real backend required.
"""

import json
import os
from dataclasses import dataclass, field
from typing import Any

import anthropic

from catalog import ALL_TOOLS, HOT_TOOLS, DEFERRED_TOOLS, Tool
from search import BM25ToolSearch


# ── Token estimation ──────────────────────────────────────────────────────────


def estimate_tokens(obj: Any) -> int:
    """Rough token count: JSON byte length / 4."""
    return len(json.dumps(obj, ensure_ascii=False)) // 4


# ── tool_search meta-tool definition ─────────────────────────────────────────
#
# This is the "directory" tool that the DeferredAgent always exposes.
# When Claude calls it, the agent runs BM25 search and injects the
# matching tool schemas into the context before the next API call.

TOOL_SEARCH_DEF: dict = {
    "name": "tool_search",
    "description": (
        "Search the tool catalog for capabilities that are not yet available in your toolset. "
        "Call this whenever you need a tool that isn't currently listed.\n\n"
        "The matching tools will be added to your toolset immediately — "
        "you can call them in your very next response.\n\n"
        "Query tips:\n"
        "  - Use domain keywords: 'customer CRM account', 'invoice finance overdue'\n"
        "  - Describe the action: 'create ticket', 'deploy rollback service'\n"
        "  - Combine intent + domain: 'list pending approvals', 'employee leave HR'\n\n"
        "Returns: names and schemas of the best-matching tools (up to top_k)."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Keyword query describing the capability you need",
            },
            "top_k": {
                "type": "integer",
                "description": "Maximum tools to return (1–5, default 3)",
                "default": 3,
            },
        },
        "required": ["query"],
    },
}


# ── Simulated tool execution ───────────────────────────────────────────────────
#
# Parameter-aware: responses reflect the actual arguments passed so that
# wrong-tool / wrong-parameter calls produce visibly wrong output rather
# than silently returning plausible-looking data.

_INVOICE_DB: list[dict] = [
    {
        "id": "inv_2001", "amount": 12_500, "currency": "USD",
        "status": "overdue", "due_date": "2026-01-15", "days_overdue": 67,
        "description": "Enterprise license Q4 2025", "customer_id": "cust_acme_001",
    },
    {
        "id": "inv_2002", "amount": 8_300, "currency": "USD",
        "status": "overdue", "due_date": "2026-02-01", "days_overdue": 50,
        "description": "Professional services Jan 2026", "customer_id": "cust_acme_001",
    },
    {
        "id": "inv_2003", "amount": 6_200, "currency": "USD",
        "status": "unpaid", "due_date": "2026-04-01", "days_overdue": 0,
        "description": "Enterprise license Q1 2026", "customer_id": "cust_acme_001",
    },
]

_ACME_CUSTOMER: dict = {
    "id": "cust_acme_001", "name": "Acme Corp", "status": "active",
    "tier": "enterprise",
    "account_manager_id": "usr_001",
    "account_manager_name": "Zhang Wei",
    "account_manager_email": "zhangwei@company.com",
    "contact_email": "billing@acme.com",
    "credit_limit": 500_000, "outstanding_balance": 20_800,
}

# Increments each time create_ticket is called — ensures unique IDs per call
_ticket_counter = 7841


def _simulate(tool_name: str, args: dict) -> dict:
    """
    Parameter-aware simulation. Key tools inspect their arguments and return
    responses that reflect what was actually passed, so wrong calls surface
    wrong results rather than silently returning plausible data.
    """
    global _ticket_counter

    # ── System tools ──────────────────────────────────────────────────────────
    if tool_name == "get_current_user":
        return {
            "id": "usr_001", "name": "Zhang Wei",
            "email": "zhangwei@company.com",
            "role": "Senior Account Manager", "department": "Sales",
        }

    if tool_name == "get_datetime":
        tz = args.get("timezone", "UTC")
        return {"utc": "2026-03-23T10:00:00Z", "timezone": tz,
                "local": "2026-03-23T18:00:00+08:00", "unix": 1742724000}

    if tool_name == "send_notification":
        # Reflect recipient and channel from args so bad calls are obvious
        recipient = args.get("recipient", "")
        channel = args.get("channel", "slack")
        return {
            "status": "sent",
            "message_id": f"msg_{abs(hash(args.get('message', ''))) % 100000:05d}",
            "recipient": recipient,
            "channel": channel,
            "urgent": args.get("urgent", False),
        }

    # ── CRM tools ─────────────────────────────────────────────────────────────
    if tool_name == "get_customer":
        name = (args.get("name") or "").lower()
        cid = args.get("customer_id", "")
        if "acme" in name or cid == "cust_acme_001":
            return dict(_ACME_CUSTOMER)
        return {"error": "customer_not_found", "query": args}

    if tool_name == "list_customers":
        _all = [{"id": "cust_acme_001", "name": "Acme Corp", "status": "active",
                 "tier": "enterprise", "account_manager_id": "usr_001"}]
        status = args.get("status")
        tier = args.get("tier")
        am = args.get("account_manager", "")
        customers = _all
        if status:
            customers = [c for c in customers if c["status"] == status]
        if tier:
            customers = [c for c in customers if c["tier"] == tier]
        if am:
            customers = [c for c in customers if am in c.get("account_manager_id", "")]
        return {"customers": customers, "total": len(customers)}

    if tool_name == "update_customer":
        cid = args.get("customer_id", "unknown")
        return {"status": "updated", "customer_id": cid, "fields": list(args.get("updates", {}).keys())}

    if tool_name == "create_customer":
        return {"id": "cust_new_001", "status": "created", "name": args.get("name")}

    if tool_name in ("get_deal", "create_deal"):
        return {"id": "deal_001", "stage": args.get("stage", "prospect"), "value": args.get("value", 0)}

    if tool_name == "submit_leave_request":
        emp_id = args.get("employee_id")
        if not emp_id:
            return {"error": "missing_required_field", "field": "employee_id"}
        known_employees = {"emp_001", "usr_001"}
        if emp_id not in known_employees:
            return {"error": "employee_not_found", "employee_id": emp_id,
                    "hint": "Use get_employee to look up a valid employee_id first"}
        return {
            "request_id": f"leave_{abs(hash(emp_id)) % 1000:03d}",
            "status": "pending",
            "employee_id": emp_id,
            "leave_type": args.get("leave_type"),
            "start_date": args.get("start_date"),
            "end_date": args.get("end_date"),
        }

    # ── Finance tools ─────────────────────────────────────────────────────────
    if tool_name == "list_invoices":
        status_filter = args.get("status")
        customer_filter = args.get("customer_id")
        due_before = args.get("due_before")
        invoices = list(_INVOICE_DB)
        if status_filter:
            invoices = [i for i in invoices if i["status"] == status_filter]
        if customer_filter:
            invoices = [i for i in invoices if i["customer_id"] == customer_filter]
        if due_before:
            invoices = [i for i in invoices if i["due_date"] < due_before]
        total_overdue = sum(i["amount"] for i in invoices if i["status"] == "overdue")
        return {"invoices": invoices, "total": len(invoices), "total_overdue_usd": total_overdue}

    if tool_name == "get_invoice":
        iid = args.get("invoice_id", "")
        by_id = {i["id"]: i for i in _INVOICE_DB}
        if iid in by_id:
            return dict(by_id[iid])
        return {"error": "invoice_not_found", "invoice_id": iid}

    if tool_name == "create_invoice":
        return {"id": "inv_new_001", "status": "draft",
                "customer_id": args.get("customer_id"), "due_date": args.get("due_date")}

    if tool_name == "process_payment":
        return {"status": "processed", "transaction_id": "txn_001",
                "invoice_id": args.get("invoice_id"), "action": args.get("action")}

    if tool_name == "get_budget":
        return {"department": args.get("department"), "allocated": 500_000, "spent": 320_000,
                "remaining": 180_000, "year": args.get("year", 2026)}

    if tool_name == "generate_financial_report":
        return {"report_id": "rpt_001", "status": "generating",
                "report_type": args.get("report_type"), "format": args.get("format", "json")}

    # ── Ticket tools ──────────────────────────────────────────────────────────
    if tool_name == "create_ticket":
        # Enforce schema-required fields so missing args produce visible errors
        missing = [f for f in ("title", "type") if not args.get(f)]
        if missing:
            return {"error": "missing_required_fields", "fields": missing,
                    "hint": f"create_ticket requires: {missing}"}
        _ticket_counter += 1
        tid = f"TKT-{_ticket_counter}"
        return {
            "ticket_id": tid, "status": "open",
            "created_at": "2026-03-23T10:05:00Z",
            "type": args["type"],
            "title": args["title"],
            "priority": args.get("priority", "medium"),
            "customer_id": args.get("customer_id"),
            "url": f"https://tickets.company.internal/{tid}",
        }

    if tool_name == "get_ticket":
        tid = args.get("ticket_id", "")
        return {"ticket_id": tid, "status": "open", "priority": "medium",
                "created_at": "2026-03-23T10:05:00Z"}

    if tool_name == "update_ticket":
        tid = args.get("ticket_id", "")
        return {"status": "updated", "ticket_id": tid,
                "new_status": args.get("status"), "new_priority": args.get("priority")}

    if tool_name == "close_ticket":
        return {"status": "closed", "ticket_id": args.get("ticket_id"),
                "resolution": args.get("resolution")}

    if tool_name == "list_tickets":
        return {"tickets": [], "total": 0,
                "filters": {k: v for k, v in args.items() if v is not None}}

    if tool_name == "assign_ticket":
        return {"status": "assigned", "ticket_id": args.get("ticket_id"),
                "assignee": args.get("assignee")}

    # ── Generic fallback — clearly marked as stub ─────────────────────────────
    # Returning "ok" here masks wrong tool calls; use a distinct status instead.
    return {
        "status": "simulated_stub",
        "warning": f"No parameter-aware simulation for '{tool_name}'. "
                   "Add a branch in _simulate() for accurate testing.",
        "tool": tool_name,
        "args_received": {k: v for k, v in args.items() if v is not None},
    }


# ── Helper: strip internal catalog fields before sending to API ───────────────


def _to_api_tool(t: Tool | dict) -> dict:
    """Return only the fields the Anthropic API accepts."""
    return {k: t[k] for k in ("name", "description", "input_schema") if k in t}


# ── Result dataclass ──────────────────────────────────────────────────────────


@dataclass
class AgentResult:
    final_text: str = ""
    tools_called: list[str] = field(default_factory=list)
    search_calls: list[dict] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    turns: int = 0

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


# ── FullAgent ─────────────────────────────────────────────────────────────────


class FullAgent:
    """
    Baseline agent: all 45 tools registered at the start of every conversation.

    Pros: simple, zero discovery overhead.
    Cons: ~10k+ tokens of tool definitions on every request, poor tool-selection
          accuracy when the model sees too many irrelevant options.
    """

    MODEL = "claude-haiku-4-5-20251001"

    def __init__(self) -> None:
        self._client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY", ""))
        self._api_tools = [_to_api_tool(t) for t in ALL_TOOLS]

    def run(self, user_message: str) -> AgentResult:
        result = AgentResult()
        messages: list[dict] = [{"role": "user", "content": user_message}]

        while True:
            resp = self._client.messages.create(
                model=self.MODEL,
                max_tokens=1024,
                tools=self._api_tools,
                messages=messages,
            )
            result.input_tokens += resp.usage.input_tokens
            result.output_tokens += resp.usage.output_tokens
            result.turns += 1

            if resp.stop_reason == "end_turn":
                for block in resp.content:
                    if hasattr(block, "text"):
                        result.final_text = block.text
                break

            if resp.stop_reason == "tool_use":
                tool_results = []
                for block in resp.content:
                    if block.type == "tool_use":
                        sim = _simulate(block.name, block.input)
                        result.tools_called.append(block.name)
                        tool_results.append(
                            {
                                "type": "tool_result",
                                "tool_use_id": block.id,
                                "content": json.dumps(sim),
                            }
                        )
                messages.append({"role": "assistant", "content": resp.content})
                messages.append({"role": "user", "content": tool_results})
            else:
                # Unexpected stop reason
                break

        return result


# ── DeferredAgent ─────────────────────────────────────────────────────────────


class DeferredAgent:
    """
    Tool-search agent: starts with 3 hot tools + tool_search meta-tool.
    Discovers and loads deferred tools on demand via BM25.

    Discovery flow per turn:
      1. Claude calls tool_search(query="...")
      2. Agent runs BM25 over DEFERRED_TOOLS
      3. Matching tool schemas are appended to the active tool list
      4. tool_search returns their names + a confirmation message
      5. Claude calls the newly available tools in the next turn

    Advantages:
      - First-turn context is ~85% smaller than FullAgent
      - Claude only sees tools relevant to the current task
      - Cache-friendly: hot tools are stable across turns
    """

    MODEL = "claude-haiku-4-5-20251001"

    def __init__(self) -> None:
        self._client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY", ""))
        self._search = BM25ToolSearch(DEFERRED_TOOLS)
        self._hot_api_tools = [_to_api_tool(t) for t in HOT_TOOLS]
        self._search_api_tool = _to_api_tool(TOOL_SEARCH_DEF)

    def run(self, user_message: str) -> AgentResult:
        result = AgentResult()
        messages: list[dict] = [{"role": "user", "content": user_message}]

        # Grow this list as tools are discovered
        loaded_tools: list[dict] = list(self._hot_api_tools)
        loaded_names: set[str] = {t["name"] for t in loaded_tools}

        while True:
            # tool_search is always the last tool so it stays stable for caching
            current_tools = loaded_tools + [self._search_api_tool]

            resp = self._client.messages.create(
                model=self.MODEL,
                max_tokens=1024,
                tools=current_tools,
                messages=messages,
            )
            result.input_tokens += resp.usage.input_tokens
            result.output_tokens += resp.usage.output_tokens
            result.turns += 1

            if resp.stop_reason == "end_turn":
                for block in resp.content:
                    if hasattr(block, "text"):
                        result.final_text = block.text
                break

            if resp.stop_reason == "tool_use":
                tool_results = []

                for block in resp.content:
                    if block.type != "tool_use":
                        continue

                    if block.name == "tool_search":
                        # ── Handle tool discovery ──────────────────────────
                        query = block.input.get("query", "")
                        top_k = min(int(block.input.get("top_k", 3)), 5)
                        found = self._search.search(query, top_k=top_k)

                        newly_loaded: list[str] = []
                        for t in found:
                            if t["name"] not in loaded_names:
                                api_t = _to_api_tool(t)
                                loaded_tools.append(api_t)
                                loaded_names.add(t["name"])
                                newly_loaded.append(t["name"])

                        result.search_calls.append(
                            {
                                "query": query,
                                "found": [t["name"] for t in found],
                                "newly_loaded": newly_loaded,
                            }
                        )

                        tool_results.append(
                            {
                                "type": "tool_result",
                                "tool_use_id": block.id,
                                "content": json.dumps(
                                    {
                                        "tools_found": [t["name"] for t in found],
                                        "message": (
                                            f"Found {len(found)} tool(s) for '{query}'. "
                                            "They are now in your toolset — call them directly."
                                        ),
                                    }
                                ),
                            }
                        )

                    else:
                        # ── Handle real tool call ──────────────────────────
                        sim = _simulate(block.name, block.input)
                        result.tools_called.append(block.name)
                        tool_results.append(
                            {
                                "type": "tool_result",
                                "tool_use_id": block.id,
                                "content": json.dumps(sim),
                            }
                        )

                messages.append({"role": "assistant", "content": resp.content})
                messages.append({"role": "user", "content": tool_results})
            else:
                break

        return result


# ── NativeToolSearchAgent ─────────────────────────────────────────────────────


class NativeToolSearchAgent:
    """
    Agent using Anthropic's server-side tool search (defer_loading=True).

    All 42 deferred tools are sent to the API marked with defer_loading=True.
    Their schemas are NOT included in the context window until Claude explicitly
    searches for them — the server runs BM25 search and injects matched schemas
    automatically before the next turn.

    Contrast with DeferredAgent (client-side):
      DeferredAgent       — we run BM25, we inject schemas, we control loaded_tools
      NativeToolSearchAgent — Anthropic API manages search + schema injection

    API requirements:
      • Tool definitions accept  defer_loading=True  (deferred tools)
      • {"type":"tool_search_tool_bm25_20251119","name":"tool_search_bm25"} triggers server BM25
      • Requires an Anthropic API tier that supports the tool_search feature.
        If the feature is unavailable the API will raise a validation error — run
        with DeferredAgent as a fallback.
    """

    MODEL = "claude-sonnet-4-6"

    def __init__(self) -> None:
        self._client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY", ""))

        # Hot tools: always included in the context window
        self._hot_api_tools = [_to_api_tool(t) for t in HOT_TOOLS]

        # Deferred tools: schemas registered with the API but excluded from context
        # until the server's BM25 matches them via a tool_search call.
        self._deferred_api_tools = [
            {**_to_api_tool(t), "defer_loading": True}
            for t in DEFERRED_TOOLS
        ]

        # Native tool_search capability — versioned server tool, no schema needed.
        self._tool_search_cap: dict = {
            "type": "tool_search_tool_bm25_20251119",
            "name": "tool_search_bm25",
        }

    def run(self, user_message: str) -> AgentResult:
        result = AgentResult()
        messages: list[dict] = [{"role": "user", "content": user_message}]

        # All tools sent upfront; server excludes deferred schemas from context
        # and only injects them when matched by tool_search.
        all_tools = (
            self._hot_api_tools
            + self._deferred_api_tools
            + [self._tool_search_cap]
        )

        while True:
            resp = self._client.messages.create(
                model=self.MODEL,
                max_tokens=1024,
                tools=all_tools,
                messages=messages,
            )
            result.input_tokens += resp.usage.input_tokens
            result.output_tokens += resp.usage.output_tokens
            result.turns += 1

            if resp.stop_reason == "end_turn":
                for block in resp.content:
                    if hasattr(block, "text"):
                        result.final_text = block.text
                break

            if resp.stop_reason in ("tool_use", "server_tool_use"):
                tool_results = []

                for block in resp.content:
                    if block.type == "server_tool_use":
                        # Server initiated a BM25 search — record the query.
                        # Do NOT send a tool_result; the server handles everything.
                        query = getattr(block, "input", {}).get("query", "")
                        result.search_calls.append({
                            "query": query,
                            "found": [],        # populated by tool_search_tool_result
                            "newly_loaded": [],
                            "server_managed": True,
                        })

                    elif block.type == "tool_search_tool_result":
                        # Server returned its search results.
                        # Shape: block.content.tool_references[].tool_name
                        if result.search_calls:
                            content = getattr(block, "content", None)
                            refs = getattr(content, "tool_references", [])
                            found_names = [
                                getattr(ref, "tool_name", "")
                                for ref in refs
                                if getattr(ref, "tool_name", "")
                            ]
                            result.search_calls[-1]["found"] = found_names

                    elif block.type == "tool_use":
                        sim = _simulate(block.name, block.input)
                        result.tools_called.append(block.name)
                        tool_results.append(
                            {
                                "type": "tool_result",
                                "tool_use_id": block.id,
                                "content": json.dumps(sim),
                            }
                        )

                messages.append({"role": "assistant", "content": resp.content})
                if tool_results:
                    messages.append({"role": "user", "content": tool_results})
            else:
                break

        return result
