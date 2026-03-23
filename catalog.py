"""
Tool catalog: 45 tools across 7 business domains.

Structure per tool:
  name          str   — snake_case identifier
  description   str   — what the tool does (used for BM25 search)
  input_schema  dict  — JSON Schema for parameters
  domain        str   — business domain group
  hot           bool  — True = always loaded; False = deferred (load via tool_search)

Chinese keyword suffixes (关键词: ...) are appended to every description so
that the bilingual BM25 engine can find tools from Chinese-language queries
across all domains, not just the demo main path.
"""

from typing import TypedDict


class Tool(TypedDict):
    name: str
    description: str
    input_schema: dict
    domain: str
    hot: bool


# ── HOT TOOLS (always in context, non-deferred) ───────────────────────────────

HOT_TOOLS: list[Tool] = [
    {
        "name": "get_current_user",
        "description": (
            "Get the current authenticated user's profile: ID, name, email, role, and department. "
            "Call this first to identify who is making the request. "
            "关键词: 当前用户 用户信息 身份 我是谁 登录用户"
        ),
        "input_schema": {"type": "object", "properties": {}, "required": []},
        "domain": "system",
        "hot": True,
    },
    {
        "name": "send_notification",
        "description": (
            "Send a notification or message to a user or team via email, Slack, or in-app alert. "
            "Use for alerts, reminders, escalations, or any user-facing communication. "
            "关键词: 通知 消息 发送 提醒 告警 联系 发消息"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "recipient": {
                    "type": "string",
                    "description": "User email, user ID, or @team-name",
                },
                "message": {
                    "type": "string",
                    "description": "Notification message body",
                },
                "channel": {
                    "type": "string",
                    "enum": ["email", "slack", "in_app"],
                    "description": "Delivery channel (default: slack)",
                },
                "urgent": {
                    "type": "boolean",
                    "description": "Mark as urgent/high-priority",
                },
            },
            "required": ["recipient", "message"],
        },
        "domain": "system",
        "hot": True,
    },
    {
        "name": "get_datetime",
        "description": (
            "Return the current UTC timestamp and optionally a timezone-localized time. "
            "Use to get today's date when evaluating overdue status or deadlines. "
            "关键词: 当前时间 日期 时间 今天 现在"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "timezone": {
                    "type": "string",
                    "description": "IANA timezone name, e.g. 'Asia/Shanghai' or 'America/New_York'",
                },
            },
            "required": [],
        },
        "domain": "system",
        "hot": True,
    },
]


# ── CRM TOOLS (deferred) ──────────────────────────────────────────────────────

CRM_TOOLS: list[Tool] = [
    {
        "name": "get_customer",
        "description": (
            "Retrieve a CRM customer/account record by ID or company name. "
            "Returns contact info, assigned account manager, contract tier, credit limit, and account status. "
            "关键词: 客户 账户 公司 查询 客户信息 客户详情"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string", "description": "Customer UUID"},
                "name": {
                    "type": "string",
                    "description": "Company name — supports fuzzy/partial match",
                },
            },
            "required": [],
        },
        "domain": "crm",
        "hot": False,
    },
    {
        "name": "list_customers",
        "description": (
            "List CRM customers/accounts with optional filters. "
            "Use to find customers by account manager, status, or contract tier. "
            "关键词: 客户 列表 查询 客户列表 所有客户"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "status": {
                    "type": "string",
                    "enum": ["active", "churned", "prospect"],
                },
                "account_manager": {
                    "type": "string",
                    "description": "Filter by account manager name or user ID",
                },
                "tier": {
                    "type": "string",
                    "enum": ["enterprise", "growth", "starter"],
                },
                "limit": {"type": "integer", "description": "Max results (default 20)"},
            },
            "required": [],
        },
        "domain": "crm",
        "hot": False,
    },
    {
        "name": "update_customer",
        "description": (
            "Update fields on a CRM customer record. "
            "Supports updating contact info, tier, status, notes, or account manager assignment. "
            "关键词: 客户 更新 修改 编辑 客户信息"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string", "description": "Customer UUID"},
                "updates": {
                    "type": "object",
                    "description": "Key-value pairs of fields to update",
                },
            },
            "required": ["customer_id", "updates"],
        },
        "domain": "crm",
        "hot": False,
    },
    {
        "name": "create_customer",
        "description": (
            "Create a new CRM customer/account record. "
            "关键词: 客户 创建 新建 添加客户"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Company name"},
                "contact_email": {"type": "string", "description": "Primary billing contact email"},
                "tier": {
                    "type": "string",
                    "enum": ["enterprise", "growth", "starter"],
                },
                "account_manager": {
                    "type": "string",
                    "description": "Assigned account manager user ID",
                },
            },
            "required": ["name", "contact_email"],
        },
        "domain": "crm",
        "hot": False,
    },
    {
        "name": "get_deal",
        "description": (
            "Retrieve a sales deal/opportunity record including stage, value, close date, "
            "and associated customer and owner. "
            "关键词: 商机 交易 机会 销售 查询 合同"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "deal_id": {"type": "string", "description": "Deal UUID"},
                "customer_id": {
                    "type": "string",
                    "description": "Filter deals by customer UUID",
                },
            },
            "required": [],
        },
        "domain": "crm",
        "hot": False,
    },
    {
        "name": "create_deal",
        "description": (
            "Create a new sales deal/opportunity in the CRM pipeline. "
            "关键词: 商机 创建 新建 销售机会 添加合同"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string", "description": "Associated customer UUID"},
                "title": {"type": "string", "description": "Deal name or title"},
                "value": {"type": "number", "description": "Estimated deal value (USD)"},
                "stage": {
                    "type": "string",
                    "enum": [
                        "prospect",
                        "qualified",
                        "proposal",
                        "negotiation",
                        "closed_won",
                        "closed_lost",
                    ],
                },
            },
            "required": ["customer_id", "title", "stage"],
        },
        "domain": "crm",
        "hot": False,
    },
]


# ── FINANCE TOOLS (deferred) ──────────────────────────────────────────────────

FINANCE_TOOLS: list[Tool] = [
    {
        "name": "get_invoice",
        "description": (
            "Retrieve a specific invoice by ID. "
            "Returns line items, amount, due date, payment status, and payment history. "
            "关键词: 发票 账单 查询 查发票 发票详情"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "invoice_id": {"type": "string", "description": "Invoice UUID"},
            },
            "required": ["invoice_id"],
        },
        "domain": "finance",
        "hot": False,
    },
    {
        "name": "list_invoices",
        "description": (
            "List invoices with filters. Use to find overdue invoices, unpaid bills, "
            "or invoices within a date range for a specific customer. "
            "关键词: 发票 账单 逾期 欠款 催收 未付 查询发票 发票列表"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "customer_id": {
                    "type": "string",
                    "description": "Filter by customer UUID",
                },
                "status": {
                    "type": "string",
                    "enum": ["paid", "unpaid", "overdue", "draft"],
                    "description": "Payment status filter",
                },
                "due_before": {
                    "type": "string",
                    "description": "ISO 8601 date — invoices due before this date",
                },
                "due_after": {
                    "type": "string",
                    "description": "ISO 8601 date — invoices due after this date",
                },
                "limit": {"type": "integer", "description": "Max results (default 20)"},
            },
            "required": [],
        },
        "domain": "finance",
        "hot": False,
    },
    {
        "name": "create_invoice",
        "description": (
            "Create a new invoice for a customer with line items and a due date. "
            "关键词: 发票 创建 开票 新建发票"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string", "description": "Customer UUID"},
                "line_items": {
                    "type": "array",
                    "description": "List of {description, quantity, unit_price}",
                },
                "due_date": {
                    "type": "string",
                    "description": "Payment due date (ISO 8601)",
                },
                "notes": {"type": "string", "description": "Optional invoice notes"},
            },
            "required": ["customer_id", "line_items", "due_date"],
        },
        "domain": "finance",
        "hot": False,
    },
    {
        "name": "process_payment",
        "description": (
            "Mark an invoice as paid, request a payment, or process a refund. "
            "Use for accounts-receivable actions on existing invoices. "
            "关键词: 支付 付款 处理 收款 退款 回款 还款"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "invoice_id": {"type": "string", "description": "Invoice UUID"},
                "action": {
                    "type": "string",
                    "enum": ["mark_paid", "request_payment", "process_refund"],
                },
                "amount": {
                    "type": "number",
                    "description": "Amount for partial payment or refund (USD)",
                },
                "payment_method": {
                    "type": "string",
                    "description": "e.g. bank_transfer, credit_card, wire",
                },
            },
            "required": ["invoice_id", "action"],
        },
        "domain": "finance",
        "hot": False,
    },
    {
        "name": "get_budget",
        "description": (
            "Retrieve budget allocation and year-to-date spending summary "
            "for a department or cost center. "
            "关键词: 预算 部门 费用 查询 成本 经费"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "department": {"type": "string", "description": "Department name or ID"},
                "year": {"type": "integer", "description": "Fiscal year (e.g. 2026)"},
                "quarter": {
                    "type": "integer",
                    "description": "Quarter 1–4; omit for full-year summary",
                },
            },
            "required": ["department"],
        },
        "domain": "finance",
        "hot": False,
    },
    {
        "name": "generate_financial_report",
        "description": (
            "Generate a financial report: P&L, AR aging, cash flow, or revenue summary "
            "for a specified date range. "
            "关键词: 财务 报表 报告 生成 账龄 损益 现金流"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "report_type": {
                    "type": "string",
                    "enum": ["pnl", "ar_aging", "cash_flow", "revenue_summary"],
                },
                "start_date": {"type": "string", "description": "Report start date (ISO 8601)"},
                "end_date": {"type": "string", "description": "Report end date (ISO 8601)"},
                "format": {
                    "type": "string",
                    "enum": ["json", "csv", "pdf"],
                    "description": "Output format (default: json)",
                },
            },
            "required": ["report_type", "start_date", "end_date"],
        },
        "domain": "finance",
        "hot": False,
    },
]


# ── TICKET TOOLS (deferred) ───────────────────────────────────────────────────

TICKET_TOOLS: list[Tool] = [
    {
        "name": "create_ticket",
        "description": (
            "Create a support, collection, incident, or task ticket. "
            "Use for customer escalations, debt collection follow-ups, ops incidents, "
            "and change requests. "
            "关键词: 工单 创建 催收 客服 新建工单 提交工单"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Ticket title or summary"},
                "description": {"type": "string", "description": "Full ticket description"},
                "type": {
                    "type": "string",
                    "enum": [
                        "support",
                        "collection",
                        "incident",
                        "change_request",
                        "task",
                    ],
                },
                "priority": {
                    "type": "string",
                    "enum": ["low", "medium", "high", "critical"],
                },
                "assignee": {
                    "type": "string",
                    "description": "Assigned user ID or @team-name",
                },
                "customer_id": {
                    "type": "string",
                    "description": "Related customer UUID (if applicable)",
                },
                "tags": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Labels or tags",
                },
            },
            "required": ["title", "type"],
        },
        "domain": "ticket",
        "hot": False,
    },
    {
        "name": "get_ticket",
        "description": (
            "Retrieve a ticket by ID. Returns current status, history, "
            "comments, attachments, and SLA info. "
            "关键词: 工单 查询 详情 状态 工单详情"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "ticket_id": {"type": "string", "description": "Ticket ID (e.g. TKT-1234)"},
            },
            "required": ["ticket_id"],
        },
        "domain": "ticket",
        "hot": False,
    },
    {
        "name": "update_ticket",
        "description": (
            "Update a ticket's status, priority, or assignee, "
            "or add a comment to the ticket thread. "
            "关键词: 工单 更新 修改 评论 状态变更"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "ticket_id": {"type": "string"},
                "status": {
                    "type": "string",
                    "enum": ["open", "in_progress", "pending", "resolved", "closed"],
                },
                "priority": {
                    "type": "string",
                    "enum": ["low", "medium", "high", "critical"],
                },
                "assignee": {
                    "type": "string",
                    "description": "New assignee user ID or @team-name",
                },
                "comment": {
                    "type": "string",
                    "description": "Add a comment to the ticket",
                },
            },
            "required": ["ticket_id"],
        },
        "domain": "ticket",
        "hot": False,
    },
    {
        "name": "close_ticket",
        "description": (
            "Resolve and close a ticket with a required resolution summary. "
            "关键词: 工单 关闭 解决 完成 结单"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "ticket_id": {"type": "string"},
                "resolution": {
                    "type": "string",
                    "description": "Resolution summary — required for audit trail",
                },
            },
            "required": ["ticket_id", "resolution"],
        },
        "domain": "ticket",
        "hot": False,
    },
    {
        "name": "list_tickets",
        "description": (
            "List tickets with filters by status, type, assignee, customer, or priority. "
            "Use to check open collection or support tickets for a customer. "
            "关键词: 工单 列表 查询 催收工单 工单列表"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "status": {
                    "type": "string",
                    "enum": ["open", "in_progress", "pending", "resolved", "closed"],
                },
                "type": {
                    "type": "string",
                    "enum": [
                        "support",
                        "collection",
                        "incident",
                        "change_request",
                        "task",
                    ],
                },
                "assignee": {"type": "string"},
                "customer_id": {"type": "string"},
                "priority": {"type": "string"},
                "limit": {"type": "integer", "description": "Max results (default 20)"},
            },
            "required": [],
        },
        "domain": "ticket",
        "hot": False,
    },
    {
        "name": "assign_ticket",
        "description": (
            "Assign or reassign a ticket to a specific user or team with an optional handoff note. "
            "关键词: 工单 分配 指派 转交 派单"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "ticket_id": {"type": "string"},
                "assignee": {"type": "string", "description": "User ID or @team-name"},
                "note": {"type": "string", "description": "Optional handoff or context note"},
            },
            "required": ["ticket_id", "assignee"],
        },
        "domain": "ticket",
        "hot": False,
    },
]


# ── KNOWLEDGE BASE TOOLS (deferred) ──────────────────────────────────────────

KB_TOOLS: list[Tool] = [
    {
        "name": "search_knowledge_base",
        "description": (
            "Full-text search across the internal knowledge base. "
            "Returns relevant articles, FAQs, and runbooks matching the query. "
            "关键词: 知识库 搜索 文档 查询 知识 FAQ 手册"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query"},
                "category": {
                    "type": "string",
                    "description": "Filter by category (e.g. 'billing', 'onboarding', 'ops')",
                },
                "limit": {"type": "integer", "description": "Max results (default 5)"},
            },
            "required": ["query"],
        },
        "domain": "knowledge",
        "hot": False,
    },
    {
        "name": "get_article",
        "description": (
            "Retrieve a knowledge base article by ID or slug. "
            "Returns full content, related articles, and metadata. "
            "关键词: 文章 知识库 查询 获取 阅读 知识文档"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "article_id": {
                    "type": "string",
                    "description": "Article UUID or URL slug",
                },
            },
            "required": ["article_id"],
        },
        "domain": "knowledge",
        "hot": False,
    },
    {
        "name": "create_article",
        "description": (
            "Create a new knowledge base article in Markdown format. "
            "关键词: 文章 创建 新建 知识库 撰写 编写文档"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "content": {"type": "string", "description": "Article body in Markdown"},
                "category": {"type": "string"},
                "tags": {"type": "array", "items": {"type": "string"}},
                "published": {
                    "type": "boolean",
                    "description": "Publish immediately (default false = draft)",
                },
            },
            "required": ["title", "content"],
        },
        "domain": "knowledge",
        "hot": False,
    },
    {
        "name": "update_article",
        "description": (
            "Update the title, content, or published status of an existing knowledge base article. "
            "关键词: 文章 更新 编辑 修改 知识库"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "article_id": {"type": "string"},
                "title": {"type": "string"},
                "content": {"type": "string", "description": "New Markdown content"},
                "published": {"type": "boolean"},
            },
            "required": ["article_id"],
        },
        "domain": "knowledge",
        "hot": False,
    },
    {
        "name": "list_articles",
        "description": (
            "List knowledge base articles filtered by category, published status, or author. "
            "关键词: 文章 列表 知识库 目录 文档列表"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "category": {"type": "string"},
                "published": {"type": "boolean"},
                "author": {"type": "string", "description": "Author name or user ID"},
                "limit": {"type": "integer"},
            },
            "required": [],
        },
        "domain": "knowledge",
        "hot": False,
    },
    {
        "name": "delete_article",
        "description": (
            "Delete or archive a knowledge base article. "
            "关键词: 文章 删除 归档 移除 下架"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "article_id": {"type": "string"},
                "archive": {
                    "type": "boolean",
                    "description": "If true, archive instead of permanently delete",
                },
            },
            "required": ["article_id"],
        },
        "domain": "knowledge",
        "hot": False,
    },
]


# ── OPS TOOLS (deferred) ──────────────────────────────────────────────────────

OPS_TOOLS: list[Tool] = [
    {
        "name": "get_server_status",
        "description": (
            "Get health status and resource utilization (CPU, memory, disk) "
            "for a service or server instance. "
            "关键词: 服务 状态 健康 监控 运维 资源 服务状态"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "service_name": {"type": "string", "description": "Service or server name"},
                "environment": {
                    "type": "string",
                    "enum": ["production", "staging", "development"],
                },
            },
            "required": ["service_name"],
        },
        "domain": "ops",
        "hot": False,
    },
    {
        "name": "restart_service",
        "description": (
            "Restart a service or container. Supports graceful and force restart modes. "
            "关键词: 重启 服务 运维 容器 重新启动"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "service_name": {"type": "string"},
                "environment": {
                    "type": "string",
                    "enum": ["production", "staging", "development"],
                },
                "graceful": {
                    "type": "boolean",
                    "description": "Graceful shutdown before restart (default true)",
                },
            },
            "required": ["service_name", "environment"],
        },
        "domain": "ops",
        "hot": False,
    },
    {
        "name": "get_logs",
        "description": (
            "Retrieve recent logs for a service. "
            "Filter by severity level and time range. "
            "关键词: 日志 查询 运维 日志查询 日志检索 错误日志"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "service_name": {"type": "string"},
                "environment": {
                    "type": "string",
                    "enum": ["production", "staging", "development"],
                },
                "severity": {
                    "type": "string",
                    "enum": ["debug", "info", "warn", "error"],
                },
                "since": {
                    "type": "string",
                    "description": "ISO 8601 datetime or relative like '1h', '30m'",
                },
                "limit": {"type": "integer", "description": "Max log lines (default 100)"},
            },
            "required": ["service_name"],
        },
        "domain": "ops",
        "hot": False,
    },
    {
        "name": "deploy_version",
        "description": (
            "Deploy a specific version or Docker tag of a service to an environment. "
            "Supports canary deployments. "
            "关键词: 部署 发布 版本 上线 运维 发布上线 灰度"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "service_name": {"type": "string"},
                "version": {
                    "type": "string",
                    "description": "Docker image tag or git SHA to deploy",
                },
                "environment": {
                    "type": "string",
                    "enum": ["production", "staging", "development"],
                },
                "canary": {
                    "type": "boolean",
                    "description": "Use canary deployment (routes 10% traffic first)",
                },
            },
            "required": ["service_name", "version", "environment"],
        },
        "domain": "ops",
        "hot": False,
    },
    {
        "name": "rollback_version",
        "description": (
            "Roll back a service to a previously deployed version. "
            "关键词: 回滚 版本 回退 运维 撤销部署 版本回退"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "service_name": {"type": "string"},
                "environment": {
                    "type": "string",
                    "enum": ["production", "staging", "development"],
                },
                "steps": {
                    "type": "integer",
                    "description": "How many versions to roll back (default 1)",
                },
            },
            "required": ["service_name", "environment"],
        },
        "domain": "ops",
        "hot": False,
    },
    {
        "name": "get_metrics",
        "description": (
            "Retrieve performance metrics — latency, error rate, throughput, CPU, or memory — "
            "for a service over a given time period. "
            "关键词: 指标 性能 监控 延迟 错误率 运维 吞吐量 QPS"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "service_name": {"type": "string"},
                "metric": {
                    "type": "string",
                    "enum": ["latency_p99", "error_rate", "rps", "cpu", "memory"],
                },
                "period": {
                    "type": "string",
                    "description": "Time window: '1h', '24h', '7d'",
                },
                "environment": {
                    "type": "string",
                    "enum": ["production", "staging", "development"],
                },
            },
            "required": ["service_name", "metric"],
        },
        "domain": "ops",
        "hot": False,
    },
]


# ── HR TOOLS (deferred) ───────────────────────────────────────────────────────

HR_TOOLS: list[Tool] = [
    {
        "name": "get_employee",
        "description": (
            "Retrieve an employee record: name, role, department, manager, "
            "contact info, and employment status. "
            "关键词: 员工 人员 查询 人事 员工信息 员工详情"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "employee_id": {"type": "string", "description": "Employee ID"},
                "email": {"type": "string", "description": "Employee work email"},
            },
            "required": [],
        },
        "domain": "hr",
        "hot": False,
    },
    {
        "name": "list_employees",
        "description": (
            "List employees with filters by department, role, reporting manager, or status. "
            "关键词: 员工 列表 人员 人事 员工列表 花名册"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "department": {"type": "string"},
                "manager_id": {"type": "string", "description": "Filter by direct manager ID"},
                "status": {
                    "type": "string",
                    "enum": ["active", "on_leave", "terminated"],
                },
                "limit": {"type": "integer"},
            },
            "required": [],
        },
        "domain": "hr",
        "hot": False,
    },
    {
        "name": "submit_leave_request",
        "description": (
            "Submit a leave or vacation request for an employee for manager approval. "
            "关键词: 请假 休假 年假 申请 员工请假 假期 病假 产假"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "employee_id": {"type": "string"},
                "leave_type": {
                    "type": "string",
                    "enum": ["annual", "sick", "parental", "unpaid"],
                },
                "start_date": {"type": "string", "description": "ISO 8601 date"},
                "end_date": {"type": "string", "description": "ISO 8601 date"},
                "reason": {"type": "string"},
            },
            "required": ["employee_id", "leave_type", "start_date", "end_date"],
        },
        "domain": "hr",
        "hot": False,
    },
    {
        "name": "get_payroll_info",
        "description": (
            "Retrieve payroll summary for an employee for a given pay period. "
            "关键词: 薪资 工资 薪酬 工资条 人事 薪水"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "employee_id": {"type": "string"},
                "period": {
                    "type": "string",
                    "description": "Pay period in YYYY-MM format, e.g. '2026-03'",
                },
            },
            "required": ["employee_id"],
        },
        "domain": "hr",
        "hot": False,
    },
    {
        "name": "update_employee",
        "description": (
            "Update employee record fields: role, department, contact info, or reporting manager. "
            "关键词: 员工 更新 修改 人事 变更 员工信息"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "employee_id": {"type": "string"},
                "updates": {
                    "type": "object",
                    "description": "Key-value pairs of fields to update",
                },
            },
            "required": ["employee_id", "updates"],
        },
        "domain": "hr",
        "hot": False,
    },
    {
        "name": "get_org_chart",
        "description": (
            "Get the organizational hierarchy tree for a department or rooted at a specific employee. "
            "关键词: 组织 架构 层级 人事 汇报关系 组织架构图"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "root_employee_id": {
                    "type": "string",
                    "description": "Root employee — returns their subtree",
                },
                "department": {
                    "type": "string",
                    "description": "Department name — returns full department tree",
                },
                "depth": {
                    "type": "integer",
                    "description": "Hierarchy levels to return (default 3)",
                },
            },
            "required": [],
        },
        "domain": "hr",
        "hot": False,
    },
]


# ── APPROVAL TOOLS (deferred) ─────────────────────────────────────────────────

APPROVAL_TOOLS: list[Tool] = [
    {
        "name": "submit_approval_request",
        "description": (
            "Submit a request that requires managerial or legal approval: "
            "expense reimbursement, system access grant, contract sign-off, "
            "policy exception, or headcount request. "
            "关键词: 审批 申请 提交审批 审核 报销 流程 走审批"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "type": {
                    "type": "string",
                    "enum": [
                        "expense",
                        "access",
                        "contract",
                        "policy_exception",
                        "headcount",
                    ],
                },
                "title": {"type": "string"},
                "description": {"type": "string"},
                "amount": {
                    "type": "number",
                    "description": "Amount in USD (for expense requests)",
                },
                "approvers": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Required approver user IDs",
                },
                "deadline": {
                    "type": "string",
                    "description": "Decision needed by (ISO 8601)",
                },
            },
            "required": ["type", "title"],
        },
        "domain": "approval",
        "hot": False,
    },
    {
        "name": "get_approval_status",
        "description": (
            "Check the current status and decision history of an approval request. "
            "关键词: 审批 状态 查询 进度 审批进度 审批结果"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "request_id": {"type": "string", "description": "Approval request ID"},
            },
            "required": ["request_id"],
        },
        "domain": "approval",
        "hot": False,
    },
    {
        "name": "approve_request",
        "description": (
            "Approve a pending approval request as the current user. "
            "关键词: 批准 审批 同意 通过 审核通过"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "request_id": {"type": "string"},
                "comment": {"type": "string", "description": "Optional approval comment"},
            },
            "required": ["request_id"],
        },
        "domain": "approval",
        "hot": False,
    },
    {
        "name": "reject_request",
        "description": (
            "Reject a pending approval request with a mandatory reason. "
            "关键词: 拒绝 审批 驳回 不通过 否决 审批拒绝"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "request_id": {"type": "string"},
                "reason": {
                    "type": "string",
                    "description": "Rejection reason — required for audit trail",
                },
            },
            "required": ["request_id", "reason"],
        },
        "domain": "approval",
        "hot": False,
    },
    {
        "name": "list_pending_approvals",
        "description": (
            "List approval requests currently pending the current user's decision. "
            "关键词: 审批 待处理 列表 待审批 待审核 我的审批"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "type": {"type": "string", "description": "Filter by request type"},
                "priority": {
                    "type": "string",
                    "enum": ["low", "normal", "urgent"],
                },
                "limit": {"type": "integer"},
            },
            "required": [],
        },
        "domain": "approval",
        "hot": False,
    },
    {
        "name": "recall_approval_request",
        "description": (
            "Cancel/recall an approval request that has not yet received a final decision. "
            "关键词: 撤回 取消 审批 撤销申请 撤回审批"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "request_id": {"type": "string"},
                "reason": {"type": "string"},
            },
            "required": ["request_id"],
        },
        "domain": "approval",
        "hot": False,
    },
]


# ── Aggregated views ───────────────────────────────────────────────────────────

DEFERRED_TOOLS: list[Tool] = (
    CRM_TOOLS
    + FINANCE_TOOLS
    + TICKET_TOOLS
    + KB_TOOLS
    + OPS_TOOLS
    + HR_TOOLS
    + APPROVAL_TOOLS
)

ALL_TOOLS: list[Tool] = HOT_TOOLS + DEFERRED_TOOLS

DOMAIN_TOOL_MAP: dict[str, list[Tool]] = {
    "system (hot)": HOT_TOOLS,
    "crm": CRM_TOOLS,
    "finance": FINANCE_TOOLS,
    "ticket": TICKET_TOOLS,
    "knowledge": KB_TOOLS,
    "ops": OPS_TOOLS,
    "hr": HR_TOOLS,
    "approval": APPROVAL_TOOLS,
}
