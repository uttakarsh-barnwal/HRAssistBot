import { z } from "zod";
import {
  EmployeeOption,
  EmployeeOptionSchema,
  EmployeeProfile,
  EmployeeProfileSchema,
  HistoryTurn,
  ParsedChatResponse,
  TokenResponse,
  TokenResponseSchema,
  parseChatResponse,
} from "../types/api";

export class UnauthorizedError extends Error {
  constructor() {
    super("Session expired. Please sign in again.");
    this.name = "UnauthorizedError";
  }
}

export interface ChatApiResult extends ParsedChatResponse {
  status: number;
  retryAfterSeconds: number | null;
}

export async function fetchEmployees(): Promise<EmployeeOption[]> {
  const res = await fetch("/auth/employees");
  if (!res.ok) {
    throw new Error("Unable to load employees.");
  }
  const data: unknown = await res.json();
  return z.array(EmployeeOptionSchema).parse(data);
}

export async function loginEmployee(employeeId: number): Promise<TokenResponse> {
  const res = await fetch("/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ employee_id: employeeId }),
  });
  if (!res.ok) {
    throw new Error("Unable to sign in.");
  }
  const data: unknown = await res.json();
  return TokenResponseSchema.parse(data);
}

export async function fetchMe(token: string): Promise<EmployeeProfile> {
  const res = await fetch("/auth/me", {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (res.status === 401) {
    throw new UnauthorizedError();
  }
  if (!res.ok) {
    throw new Error("Unable to load profile.");
  }
  const data: unknown = await res.json();
  return EmployeeProfileSchema.parse(data);
}

export async function sendChat(
  token: string,
  message: string,
  history: HistoryTurn[],
): Promise<ChatApiResult> {
  const cappedHistory = history.slice(-6).map((turn) => ({
    role: turn.role,
    text: turn.text,
  }));

  let res: Response;
  try {
    res = await fetch("/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        message,
        history: cappedHistory,
      }),
    });
  } catch {
    return {
      status: 0,
      retryAfterSeconds: null,
      widgetInvalid: false,
      response: {
        request_id: "network-error",
        message: "Unable to reach the server. Please check your connection and try again.",
        widget: null,
        error: {
          code: "NETWORK_ERROR",
          message: "Network request failed.",
          retryable: true,
        },
      },
    };
  }

  if (res.status === 401) {
    throw new UnauthorizedError();
  }

  const retryAfterHeader = res.headers.get("Retry-After");
  const parsedRetryAfter = retryAfterHeader ? Number.parseInt(retryAfterHeader, 10) : NaN;
  const retryAfterSeconds = Number.isFinite(parsedRetryAfter) && parsedRetryAfter > 0
    ? parsedRetryAfter
    : null;

  let rawBody: unknown;
  try {
    rawBody = await res.json();
  } catch {
    rawBody = null;
  }

  const parsed = parseChatResponse(rawBody);
  return {
    status: res.status,
    retryAfterSeconds,
    ...parsed,
  };
}
