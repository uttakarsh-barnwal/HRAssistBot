import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "../App";
import { WidgetRenderer } from "../components/widgets/WidgetRenderer";
import { parseChatResponse } from "../types/api";

describe("Widget rendering and validation", () => {
  it("renders LeaveBalanceWidget, EmployeeProfileWidget, and LeaveHistoryWidget", () => {
    const { rerender } = render(
      <WidgetRenderer
        widget={{
          type: "leave_balance",
          items: [{ leave_type: "Annual", quota: 18, used: 8, remaining: 10 }],
          total_remaining: 10,
        }}
      />,
    );
    expect(screen.getByTestId("leave-balance-widget")).toBeInTheDocument();
    expect(screen.getByText("Total remaining: 10 days")).toBeInTheDocument();

    rerender(
      <WidgetRenderer
        widget={{
          type: "employee_profile",
          id: 2,
          name: "Rahul Verma",
          email: "rahul.verma@acmesoftware.com",
          department: "Engineering",
          designation: "Senior Software Engineer",
          manager_name: "Priya Sharma",
          join_date: "2022-06-01",
          location: "Bengaluru",
        }}
      />,
    );
    expect(screen.getByTestId("employee-profile-widget")).toBeInTheDocument();
    expect(screen.getByText("Priya Sharma")).toBeInTheDocument();

    rerender(
      <WidgetRenderer
        widget={{
          type: "leave_history",
          rows: [
            {
              id: 10,
              leave_type: "Annual",
              start_date: "2026-12-21",
              end_date: "2026-12-22",
              status: "pending",
              days: 2,
            },
          ],
        }}
      />,
    );
    expect(screen.getByTestId("leave-history-widget")).toBeInTheDocument();
    expect(screen.getByText("pending")).toBeInTheDocument();
  });

  it("falls back cleanly when widget payload fails Zod validation", () => {
    const parsed = parseChatResponse({
      request_id: "req-1",
      message: "Here is your leave balance.",
      widget: { type: "leave_balance", items: "not-an-array" },
      error: null,
    });

    expect(parsed.widgetInvalid).toBe(true);
    expect(parsed.response.widget).toBeNull();
    expect(parsed.response.message).toBe("Here is your leave balance.");

    render(
      <div>
        <p>{parsed.response.message}</p>
        <WidgetRenderer widget={parsed.response.widget} widgetInvalid={parsed.widgetInvalid} />
      </div>,
    );
    expect(screen.getByText("Here is your leave balance.")).toBeInTheDocument();
    expect(screen.getByText("Couldn't display this card.")).toBeInTheDocument();
  });
});

describe("Chat retry and 401 handling", () => {
  afterEach(() => {
    sessionStorage.clear();
    vi.restoreAllMocks();
  });

  it("retries the last message when Retry button is clicked", async () => {
    sessionStorage.setItem("hrassist_jwt", "fake-jwt");

    const fetchMock = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/auth/me")) {
        return new Response(
          JSON.stringify({
            id: 2,
            name: "Rahul Verma",
            email: "rahul.verma@acmesoftware.com",
            department: "Engineering",
            designation: "Senior Software Engineer",
            manager_id: 1,
            manager_name: "Priya Sharma",
            join_date: "2022-06-01",
            location: "Bengaluru",
          }),
          { status: 200 },
        );
      }
      if (url.endsWith("/chat")) {
        const chatCalls = fetchMock.mock.calls.filter(([u]) => String(u).endsWith("/chat"));
        if (chatCalls.length === 1) {
          return new Response(
            JSON.stringify({
              request_id: "req-err",
              message: "Temporary error, please retry.",
              widget: null,
              error: { code: "LLM_UNAVAILABLE", message: "Unavailable", retryable: true },
            }),
            { status: 200 },
          );
        }
        return new Response(
          JSON.stringify({
            request_id: "req-ok",
            message: "You have 23 days remaining.",
            widget: {
              type: "leave_balance",
              items: [{ leave_type: "Annual", quota: 18, used: 8, remaining: 10 }],
              total_remaining: 23,
            },
            error: null,
          }),
          { status: 200 },
        );
      }
      return new Response("Not found", { status: 404 });
    });

    vi.stubGlobal("fetch", fetchMock);
    render(<App />);

    await screen.findByText(/Signed in as Rahul Verma/);
    fireEvent.click(screen.getByRole("button", { name: "My leave balance" }));

    await screen.findByText("Temporary error, please retry.");
    const retryBtn = screen.getByRole("button", { name: "Retry" });
    fireEvent.click(retryBtn);

    await screen.findByText("You have 23 days remaining.");
    expect(screen.getByTestId("leave-balance-widget")).toBeInTheDocument();

    const chatBodies = fetchMock.mock.calls
      .filter(([u]) => String(u).endsWith("/chat"))
      .map(([, init]) => JSON.parse(String(init?.body)));
    expect(chatBodies).toHaveLength(2);
    expect(chatBodies[0].message).toBe("My leave balance");
    expect(chatBodies[1].message).toBe("My leave balance");
  });

  it("logs out and returns to login screen on 401", async () => {
    sessionStorage.setItem("hrassist_jwt", "expired-jwt");

    const fetchMock = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/auth/me")) {
        return new Response(JSON.stringify({ detail: "Invalid token" }), { status: 401 });
      }
      if (url.endsWith("/auth/employees")) {
        return new Response(JSON.stringify([{ id: 2, name: "Rahul Verma" }]), { status: 200 });
      }
      return new Response("Not found", { status: 404 });
    });

    vi.stubGlobal("fetch", fetchMock);
    render(<App />);

    await waitFor(() => {
      expect(screen.getByLabelText("Sign in as")).toBeInTheDocument();
    });
    expect(sessionStorage.getItem("hrassist_jwt")).toBeNull();
  });
});
