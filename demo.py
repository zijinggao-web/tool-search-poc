"""
Tool Search POC — comparison demo.

Usage
-----
# Token math only (no API key needed):
    python demo.py

# Live API calls — FullAgent vs DeferredAgent side-by-side:
    ANTHROPIC_API_KEY=sk-... python demo.py --live

# Debug BM25 search results only:
    python demo.py --search "invoice overdue payment"
"""

import json
import os
import sys

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from agent import TOOL_SEARCH_DEF, AgentResult, DeferredAgent, FullAgent, estimate_tokens
from catalog import ALL_TOOLS, DEFERRED_TOOLS, DOMAIN_TOOL_MAP, HOT_TOOLS
from search import BM25ToolSearch

console = Console()

# The demo scenario: requires CRM + Finance + Ticket tools (all deferred)
DEMO_QUERY = (
    "帮我查一下客户 Acme Corp 的最新发票情况，"
    "找出逾期超过30天的发票，"
    "给对应的 Account Manager 发消息提醒，"
    "并为每张逾期发票创建一个催收工单。"
)


# ── Section: catalog overview ─────────────────────────────────────────────────


def show_catalog_overview() -> None:
    console.print()
    console.print(
        Panel("[bold cyan]工具目录概览  Tool Catalog Overview[/bold cyan]", expand=False)
    )

    table = Table(box=box.ROUNDED, header_style="bold magenta", show_lines=False)
    table.add_column("Domain", style="cyan", width=14)
    table.add_column("Tools", justify="right", width=7)
    table.add_column("Hot", justify="center", width=5)
    table.add_column("Deferred", justify="center", width=10)
    table.add_column("Est. Tokens", justify="right", width=13)

    total_tools = total_tokens = 0

    for domain, tools in DOMAIN_TOOL_MAP.items():
        hot_count = sum(1 for t in tools if t.get("hot"))
        def_count = sum(1 for t in tools if not t.get("hot"))
        tokens = sum(estimate_tokens(t) for t in tools)
        table.add_row(
            domain,
            str(len(tools)),
            str(hot_count) if hot_count else "—",
            str(def_count) if def_count else "—",
            f"{tokens:,}",
        )
        total_tools += len(tools)
        total_tokens += tokens

    table.add_section()
    table.add_row(
        "[bold]TOTAL[/bold]",
        f"[bold]{total_tools}[/bold]",
        f"[bold]{len(HOT_TOOLS)}[/bold]",
        f"[bold]{len(DEFERRED_TOOLS)}[/bold]",
        f"[bold]{total_tokens:,}[/bold]",
    )
    console.print(table)


# ── Section: token cost comparison ───────────────────────────────────────────
#
# Every API call re-sends the full current_tools list — so tool tokens
# accumulate across turns.  First-turn savings look dramatic but undercount
# the real difference.  This section shows both.


def _tool_tokens_per_turn(
    all_tool_tokens: int,
    hot_tok: int,
    search_tok: int,
    avg_deferred_tok: int,
    n_turns: int = 5,
    tools_loaded_per_search: int = 3,
) -> tuple[list[int], list[int]]:
    """
    Estimate tool-definition tokens sent on each turn for the demo scenario.

    FullAgent: same full catalog every turn.
    DeferredAgent (5-turn demo):
      T1 – hot + search_tool                (first search for CRM)
      T2 – hot + 3 CRM + search_tool        (after T1 result; second search for Finance)
      T3 – hot + 3 CRM + 3 Finance + …      (no new search; uses list_invoices)
      T4 – same as T3                        (third search for Ticket tools)
      T5 – hot + 3 CRM + 3 Finance + 3 Tkt  (creates tickets, sends notification)
    """
    batch = tools_loaded_per_search * avg_deferred_tok
    base = hot_tok + search_tok

    full = [all_tool_tokens] * n_turns
    deferred = [
        base,               # T1: 3 hot + search
        base + batch,       # T2: + 3 CRM loaded after T1
        base + 2 * batch,   # T3: + 3 Finance loaded after T2
        base + 2 * batch,   # T4: same (ticket search result available for T5)
        base + 3 * batch,   # T5: + 3 Ticket loaded after T4
    ]
    return full, deferred


def show_token_comparison() -> None:
    console.print()
    console.print(
        Panel("[bold cyan]Token 成本估算  Token Cost Estimate[/bold cyan]", expand=False)
    )

    system_tokens = 150
    query_tokens = estimate_tokens(DEMO_QUERY)
    fixed_per_turn = system_tokens + query_tokens  # same for both agents

    all_tool_tokens = sum(estimate_tokens(t) for t in ALL_TOOLS)
    hot_tok = sum(estimate_tokens(t) for t in HOT_TOOLS)
    search_tok = estimate_tokens(TOOL_SEARCH_DEF)
    avg_deferred_tok = (
        sum(estimate_tokens(t) for t in DEFERRED_TOOLS) // len(DEFERRED_TOOLS)
    )

    full_turns, deferred_turns = _tool_tokens_per_turn(
        all_tool_tokens, hot_tok, search_tok, avg_deferred_tok
    )

    # History overhead grows each turn (assistant call + tool results ≈ 350 tok/turn)
    history_overhead_per_turn = 350
    history = [i * history_overhead_per_turn for i in range(5)]  # [0, 350, 700, ...]

    full_total = sum(
        full_turns[i] + fixed_per_turn + history[i] for i in range(5)
    )
    deferred_total = sum(
        deferred_turns[i] + fixed_per_turn + history[i] for i in range(5)
    )

    first_full = full_turns[0] + fixed_per_turn
    first_def = deferred_turns[0] + fixed_per_turn
    first_savings_pct = (1 - first_def / first_full) * 100
    total_savings_pct = (1 - deferred_total / full_total) * 100

    table = Table(box=box.ROUNDED, header_style="bold magenta", min_width=70)
    table.add_column("Metric", style="white", min_width=30, no_wrap=False)
    table.add_column("FullAgent", justify="right", style="red", min_width=12)
    table.add_column("Deferred", justify="right", style="green", min_width=12)

    # ── Turn-by-turn tool tokens ───────────────────────────────────────────────
    for i in range(5):
        table.add_row(
            f"Turn {i+1} tool schemas",
            f"{full_turns[i]:,}",
            f"{deferred_turns[i]:,}",
        )
    table.add_section()

    # ── First-turn totals ─────────────────────────────────────────────────────
    table.add_row(
        "Turn 1 total (tools+sys+query)",
        f"{first_full:,}",
        f"{first_def:,}",
    )
    table.add_row(
        "  Turn-1 savings",
        "—",
        f"[green]~{first_savings_pct:.0f}% fewer[/green]",
    )
    table.add_section()

    # ── 5-turn cumulative totals ──────────────────────────────────────────────
    table.add_row(
        "5-turn cumulative input tokens",
        f"{full_total:,}",
        f"{deferred_total:,}",
    )
    table.add_row(
        "  5-turn savings",
        "—",
        f"[bold green]~{total_savings_pct:.0f}% fewer[/bold green]",
    )

    console.print(table)
    console.print(
        f"  [dim]Every API call re-sends active tool schemas — tokens accumulate across turns.\n"
        f"  History ~{history_overhead_per_turn} tok/turn | "
        f"{len(ALL_TOOLS)} tools total | avg {avg_deferred_tok} tok/tool.[/dim]"
    )


# ── Section: simulated conversation trace ────────────────────────────────────


def show_simulated_trace() -> None:
    console.print()
    console.print(
        Panel(
            "[bold cyan]模拟对话追踪  Simulated Conversation Trace[/bold cyan]\n"
            "[dim](DeferredAgent — no API key needed)[/dim]",
            expand=False,
        )
    )
    console.print(f"  [bold]Query:[/bold] {DEMO_QUERY}\n")

    steps = [
        {
            "turn": 1,
            "context_size": "3 hot + tool_search  =  4 tools",
            "action": "tool_search",
            "args": 'query="customer CRM Acme Corp account"',
            "result": "get_customer, list_customers, update_customer  [3 CRM tools loaded]",
        },
        {
            "turn": 2,
            "context_size": "3 hot + 3 crm + tool_search  =  7 tools",
            "action": "get_customer  +  tool_search",
            "args": 'name="Acme Corp"  |  query="invoice finance overdue payment"',
            "result": (
                "Customer: Acme Corp (account manager: Zhang Wei)\n"
                "    list_invoices, get_invoice, process_payment  [3 Finance tools loaded]"
            ),
        },
        {
            "turn": 3,
            "context_size": "3 hot + 3 crm + 3 finance + tool_search  =  10 tools",
            "action": "list_invoices",
            "args": 'customer_id="cust_acme_001", status="overdue"',
            "result": (
                "2 overdue invoices:\n"
                "    inv_2001: $12,500  due 2026-01-15  (67 days overdue)\n"
                "    inv_2002: $8,300   due 2026-02-01  (50 days overdue)"
            ),
        },
        {
            "turn": 4,
            "context_size": "10 tools",
            "action": "tool_search",
            "args": 'query="create collection ticket escalation"',
            "result": "create_ticket, list_tickets, assign_ticket  [3 Ticket tools loaded]",
        },
        {
            "turn": 5,
            "context_size": "3 hot + 3 crm + 3 finance + 3 ticket + tool_search  =  13 tools",
            "action": "create_ticket × 2  +  send_notification",
            "args": (
                "type=collection, customer_id=cust_acme_001, invoice=inv_2001\n"
                "    type=collection, customer_id=cust_acme_001, invoice=inv_2002\n"
                '    recipient="zhangwei@company.com", channel=slack'
            ),
            "result": "TKT-7842 created (inv_2001)  |  TKT-7843 created (inv_2002)  |  Slack notification sent",
        },
    ]

    for step in steps:
        is_search = "tool_search" in step["action"] and "+" not in step["action"]
        label = "[yellow]SEARCH[/yellow]" if is_search else "[blue]EXECUTE[/blue]"
        console.print(
            f"  Turn [bold]{step['turn']}[/bold]  {label}  "
            f"[cyan]{step['action']}[/cyan]"
        )
        console.print(f"    [dim]args:    {step['args']}[/dim]")
        console.print(f"    [green]result:  {step['result']}[/green]")
        console.print(f"    [dim italic]context: {step['context_size']}[/dim italic]")
        console.print()

    console.print(
        "  [bold green]Done:[/bold green] "
        "2 overdue invoices found — 2 collection tickets created — "
        "account manager notified via Slack."
    )
    console.print()
    console.print(
        "  [dim]Context grew from 4 tools → 13 tools across 5 turns.\n"
        "  FullAgent would have sent all 45 tool schemas from turn 1.[/dim]"
    )


# ── Section: BM25 search debug ────────────────────────────────────────────────


def show_search_results(query: str) -> None:
    console.print()
    console.print(Panel(f"[bold cyan]BM25 Search Debug[/bold cyan]  query={query!r}", expand=False))
    engine = BM25ToolSearch(DEFERRED_TOOLS)
    results = engine.search_with_scores(query, top_k=8)

    if not results:
        console.print("  [yellow]No results.[/yellow]")
        return

    table = Table(box=box.SIMPLE, header_style="bold magenta")
    table.add_column("Rank", width=6, justify="right")
    table.add_column("Tool name", style="cyan", width=30)
    table.add_column("Domain", width=12)
    table.add_column("BM25 score", justify="right", width=12)

    for i, (tool, score) in enumerate(results, 1):
        table.add_row(str(i), tool["name"], tool.get("domain", ""), f"{score:.3f}")

    console.print(table)


# ── Section: live API run ─────────────────────────────────────────────────────


def _print_result(label: str, style: str, result: AgentResult) -> None:
    console.print(f"  [{style}]{label}[/{style}]")
    console.print(f"    Input tokens:   [{style}]{result.input_tokens:,}[/{style}]")
    console.print(f"    Output tokens:  {result.output_tokens:,}")
    console.print(f"    Total tokens:   {result.total_tokens:,}")
    console.print(f"    API turns:      {result.turns}")
    if result.search_calls:
        console.print(f"    Search calls:   {len(result.search_calls)}")
        for sc in result.search_calls:
            newly = sc["newly_loaded"]
            console.print(
                f"      query={sc['query']!r} -> {sc['found']}"
                + (f"  [+{len(newly)} new]" if newly else "  [already loaded]")
            )
    console.print(f"    Tools called:   {result.tools_called}")
    if result.final_text:
        preview = result.final_text[:300].replace("\n", " ")
        console.print(f"    Response:       {preview}{'...' if len(result.final_text) > 300 else ''}")
    console.print()


def run_live_demo() -> None:
    console.print()
    console.print(Panel("[bold yellow]LIVE DEMO  实时 API 对比[/bold yellow]", expand=False))
    console.print(f"  [bold]Query:[/bold] {DEMO_QUERY}\n")

    full_result = deferred_result = None

    # ── FullAgent ──────────────────────────────────────────────────────────────
    console.print("[bold]Running FullAgent (全量注册)...[/bold]")
    try:
        full_result = FullAgent().run(DEMO_QUERY)
        _print_result("FullAgent results", "red", full_result)
    except Exception as exc:
        console.print(f"  [red]FullAgent error: {exc}[/red]\n")

    # ── DeferredAgent ──────────────────────────────────────────────────────────
    console.print("[bold]Running DeferredAgent (延迟加载)...[/bold]")
    try:
        deferred_result = DeferredAgent().run(DEMO_QUERY)
        _print_result("DeferredAgent results", "green", deferred_result)
    except Exception as exc:
        console.print(f"  [red]DeferredAgent error: {exc}[/red]\n")

    # ── Side-by-side comparison ────────────────────────────────────────────────
    if full_result and deferred_result:
        console.print("[bold]Side-by-side comparison[/bold]")
        table = Table(box=box.SIMPLE, header_style="bold")
        table.add_column("Metric", min_width=22)
        table.add_column("FullAgent", justify="right", style="red", min_width=14)
        table.add_column("DeferredAgent", justify="right", style="green", min_width=16)
        table.add_column("Savings", justify="right", style="yellow", min_width=10)

        def savings(a: int, b: int) -> str:
            if a == 0:
                return "—"
            pct = (1 - b / a) * 100
            return f"{pct:+.1f}%"

        table.add_row(
            "Input tokens",
            f"{full_result.input_tokens:,}",
            f"{deferred_result.input_tokens:,}",
            savings(full_result.input_tokens, deferred_result.input_tokens),
        )
        table.add_row(
            "Total tokens",
            f"{full_result.total_tokens:,}",
            f"{deferred_result.total_tokens:,}",
            savings(full_result.total_tokens, deferred_result.total_tokens),
        )
        table.add_row("API turns", str(full_result.turns), str(deferred_result.turns), "—")
        table.add_row(
            "tool_search calls", "0", str(len(deferred_result.search_calls)), "—"
        )
        console.print(table)


# ── Entry point ───────────────────────────────────────────────────────────────


def main() -> None:
    args = sys.argv[1:]

    # --search <query>: debug BM25 results
    if "--search" in args:
        idx = args.index("--search")
        query = args[idx + 1] if idx + 1 < len(args) else ""
        if not query:
            console.print("[red]Usage: python demo.py --search \"your query here\"[/red]")
            sys.exit(1)
        show_search_results(query)
        return

    console.print(
        Panel(
            "[bold]Tool Search POC[/bold]\n"
            "演示「全量工具注册」vs「延迟加载 + 动态搜索」的 token 成本差异\n"
            "[dim]Full-registration vs Deferred-loading + dynamic BM25 tool search[/dim]",
            style="blue",
            expand=False,
        )
    )

    show_catalog_overview()
    show_token_comparison()
    show_simulated_trace()

    if "--live" in args:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            console.print(
                "\n[red]ANTHROPIC_API_KEY is not set. "
                "Export it before running with --live.[/red]"
            )
            sys.exit(1)
        run_live_demo()
    else:
        console.print(
            "\n[dim]To run real Claude API calls and compare actual token usage:[/dim]"
        )
        console.print(
            "  [bold]ANTHROPIC_API_KEY=sk-... python demo.py --live[/bold]\n"
        )
        console.print(
            "[dim]To debug BM25 search rankings:[/dim]"
        )
        console.print(
            '  [bold]python demo.py --search "invoice overdue payment"[/bold]\n'
        )


if __name__ == "__main__":
    main()
