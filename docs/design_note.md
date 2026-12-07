# Design Note: Acme Software HR Assistant

## 1. Architecture

The system separates conversational orchestration from data access and UI rendering:

- **Database Layer (`backend/app/db`)**: SQLite with `employees`, `leave_types`, `leave_balances`, and `leave_requests`. All queries in `queries.py` are pure, parameterized SQL functions returning typed Pydantic v2 models (`EmployeeProfile`, `LeaveBalancesResult`, `LeaveHistoryResult`). Total remaining leave is summed in Python, not SQL or the LLM.
- **Policy Store (`backend/app/data/leave_policy.md`)**: Markdown document split into titled `##` sections (`Leave Quotas`, `Accrual`, `Notice Period`, `Sick-Note Rule`), deliberately omitting any carry-forward rule.
- **Auth (`backend/app/auth`)**: Mock sign-in (`POST /auth/login`) issues a 1-hour HS256 JWT containing only `sub` (employee ID). `current_employee` validates the Bearer token on `/auth/me` and `/chat`.
- **Chat Orchestrator (`backend/app/chat`)**: Validates input, runs deterministic pre-LLM guards, executes a manual tool-calling loop via `LLMClient` (`GeminiLLMClient` using `google-genai`), verifies numeric/date grounding, builds widgets deterministically from tool outputs, and logs structured JSON.
- **Frontend (`frontend/src`)**: Strict-TypeScript React + Vite app. API responses are validated at runtime with Zod; widgets are wrapped in an `ErrorBoundary` and all text is rendered as plain JSX text.

## 2. How Hallucinations Are Prevented

1. **Forced First-Turn Tool Call & Empty-Log Safety Net**: On iteration 0 of `handle_chat`, `GeminiLLMClient.generate` sets `FunctionCallingConfig(mode="ANY")`, requiring the model to invoke a tool before answering. If the loop ever finishes with an empty `executor.call_log`, model text is discarded and replaced with the fixed `out_of_scope` refusal.
2. **Low Temperature & Tool-Only Grounding**: `GeminiLLMClient` runs at `temperature=0.0` with `SYSTEM_PROMPT` instructing the model to state only numbers, dates, and names present in tool results and never perform arithmetic.
3. **Explicit Not-Found Paths**: `get_leave_balances` returns `leave_type_found=False` for unknown types (e.g., `"maternity"`), and `get_leave_policy` returns `{"found": False}` when no section matches (e.g., `"carry forward"`), preventing the model from guessing.
4. **Post-Generation Number & Date Verification**: `verify_model_output` extracts all numbers and `YYYY-MM-DD` dates from the model's final text and checks them against values collected from this turn's `ToolExecutor.tool_outputs`. On mismatch, it retries once with a corrective prompt; on a second failure, it replaces the text with `build_deterministic_fallback(tool_outputs)`.
5. **Backend-Built Widgets**: `LeaveBalanceWidget`, `EmployeeProfileWidget`, and `LeaveHistoryWidget` are constructed exclusively by backend Python builders from `ToolExecutor.tool_outputs`, never from LLM text.

## 3. Access Control

- **Session-Injected Identity**: Downstream queries and `ToolExecutor` receive `employee_id` exclusively from the `current_employee` FastAPI dependency (decoded from the signed JWT `sub`), never from request bodies or query parameters.
- **No `employee_id` Tool Parameter**: None of the five `FunctionDeclaration`s accept `employee_id`. `ToolExecutor` validates arguments with Pydantic `ConfigDict(extra="forbid")`, rejecting any attempt by the model to pass `employee_id` or unknown arguments.
- **Deterministic Other-Employee Guard**: Before calling the LLM, `mentions_other_employee` checks for other employees' name tokens (length >= 3, excluding tokens in the signed-in user's own name) and role/group nouns (`manager`, `boss`, `team`, `direct reports`, `colleagues`, `everyone`, `all employees`, `someone`) paired with HR data nouns (`balance`, `leave`, `leaves`, `days`, `history`), while allowing `"Who is my manager?"`.
- **Verification**: Covered in `test_auth.py`, `test_tools_and_schemas.py`, `test_chat.py`, and `test_security_and_grounding.py`.

## 4. Guardrails

- **Scope & Refusals**: Out-of-scope, unsupported write actions (e.g., applying for leave), other-employee queries, and prompt-injection attempts route to `decline(reason)` and return fixed code-templated refusal messages with `widget=None`.
- **Prompt Injection Defense in Depth**: `is_obvious_prompt_injection` short-circuits common injection phrases before any LLM call; user input is placed strictly in user turns and never concatenated into `SYSTEM_PROMPT`.
- **No Model-Generated SQL**: The model can only invoke the 5 predefined tools; all SQL in `queries.py` is parameterized.
- **Input/Output Validation & Rate Limiting**: `ChatRequest` strips ASCII control characters, enforces 1–500 character messages, caps `history` to the last 6 turns, and restricts history roles to `user`/`model`/`assistant`. `ChatResponse` enforces a 2000-character message cap. `SlidingWindowRateLimiter` enforces `RATE_LIMIT_PER_MIN` per employee, returning `429` with `Retry-After`.

## 5. Error Handling & Observability

- **Safe Error Boundaries**: `sqlite3.Error` is wrapped in `DataAccessError` without leaking raw SQLite messages. `GeminiLLMClient` applies a 15-second timeout and up to 3 retries with exponential backoff + jitter on `429`, `5xx`, and timeouts; non-retryable API errors (400/401/403/404) map to `LLMMalformedError(code="LLM_REQUEST_REJECTED", retryable=False)`. Empty candidates, malformed calls, and safety blocks return structured `ChatResponse` errors.
- **Global Exception Handler**: Unhandled exceptions return a `500` `ChatResponse`-shaped payload (`retryable=True`) and log only `request_id` and exception class name.
- **Structured Logging**: `log_chat_event` emits JSON with `request_id`, `employee_id`, tool names + arg keys, `latency_ms`, and `error_code`—omitting message content and leave data values.

## 6. Assumptions, Limitations, and Next Steps

- **Assumptions**: Mock dropdown authentication (no passwords/SSO), single calendar year (`2026`), and read-only HR queries.
- **Known Limitations**:
  - `verify_model_output` checks numbers and ISO dates via regex; it will not catch paraphrased non-numeric hallucinations (e.g., an invented department name) or spelled-out numbers (e.g., `"twelve"`).
  - `SlidingWindowRateLimiter` is in-memory and per-process, so limits reset on restart and are not shared across multiple workers.
  - `is_obvious_prompt_injection` and `mentions_other_employee` are heuristic/token-based; `get_leave_policy` uses keyword matching rather than semantic search.
- **With More Time**: Add Redis-backed rate limiting, OIDC/SSO authentication, embedding/hybrid retrieval for larger HR policy corpora, NLI/claim-level output verification, and a CI workflow running both mocked tests and scheduled live evaluations.
