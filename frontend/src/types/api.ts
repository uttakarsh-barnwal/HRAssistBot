import { z } from "zod";

export const EmployeeOptionSchema = z.object({
  id: z.number(),
  name: z.string(),
});
export type EmployeeOption = z.infer<typeof EmployeeOptionSchema>;

export const TokenResponseSchema = z.object({
  access_token: z.string(),
  token_type: z.string(),
});
export type TokenResponse = z.infer<typeof TokenResponseSchema>;

export const EmployeeProfileSchema = z.object({
  id: z.number(),
  name: z.string(),
  email: z.string(),
  department: z.string(),
  designation: z.string(),
  manager_id: z.number().nullable(),
  manager_name: z.string().nullable(),
  join_date: z.string(),
  location: z.string(),
});
export type EmployeeProfile = z.infer<typeof EmployeeProfileSchema>;

export const LeaveBalanceWidgetItemSchema = z.object({
  leave_type: z.string(),
  quota: z.number(),
  used: z.number(),
  remaining: z.number(),
});
export type LeaveBalanceWidgetItem = z.infer<typeof LeaveBalanceWidgetItemSchema>;

export const LeaveBalanceWidgetSchema = z.object({
  type: z.literal("leave_balance"),
  items: z.array(LeaveBalanceWidgetItemSchema),
  total_remaining: z.number(),
});
export type LeaveBalanceWidget = z.infer<typeof LeaveBalanceWidgetSchema>;

export const EmployeeProfileWidgetSchema = z.object({
  type: z.literal("employee_profile"),
  id: z.number(),
  name: z.string(),
  email: z.string(),
  department: z.string(),
  designation: z.string(),
  manager_name: z.string().nullable(),
  join_date: z.string(),
  location: z.string(),
});
export type EmployeeProfileWidget = z.infer<typeof EmployeeProfileWidgetSchema>;

export const LeaveHistoryRowSchema = z.object({
  id: z.number(),
  leave_type: z.string(),
  start_date: z.string(),
  end_date: z.string(),
  status: z.enum(["approved", "pending", "rejected"]),
  days: z.number(),
});
export type LeaveHistoryRow = z.infer<typeof LeaveHistoryRowSchema>;

export const LeaveHistoryWidgetSchema = z.object({
  type: z.literal("leave_history"),
  rows: z.array(LeaveHistoryRowSchema),
});
export type LeaveHistoryWidget = z.infer<typeof LeaveHistoryWidgetSchema>;

export const WidgetSchema = z.discriminatedUnion("type", [
  LeaveBalanceWidgetSchema,
  EmployeeProfileWidgetSchema,
  LeaveHistoryWidgetSchema,
]);
export type Widget = z.infer<typeof WidgetSchema>;

export const ErrorDetailSchema = z.object({
  code: z.string(),
  message: z.string(),
  retryable: z.boolean(),
});
export type ErrorDetail = z.infer<typeof ErrorDetailSchema>;

export const ChatResponseSchema = z.object({
  request_id: z.string(),
  message: z.string().max(2000),
  widget: WidgetSchema.nullable(),
  error: ErrorDetailSchema.nullable(),
});
export type ChatResponse = z.infer<typeof ChatResponseSchema>;

export interface HistoryTurn {
  role: "user" | "model";
  text: string;
}

export interface ParsedChatResponse {
  response: ChatResponse;
  widgetInvalid: boolean;
}

const ChatEnvelopeSchema = z.object({
  request_id: z.string(),
  message: z.string().max(2000),
  widget: z.unknown().nullable().optional(),
  error: ErrorDetailSchema.nullable().optional(),
});

export function parseChatResponse(raw: unknown): ParsedChatResponse {
  const envelope = ChatEnvelopeSchema.safeParse(raw);
  if (!envelope.success) {
    return {
      widgetInvalid: false,
      response: {
        request_id: "client-parse-error",
        message: "Received an unexpected response from the server. Please try again.",
        widget: null,
        error: {
          code: "INVALID_RESPONSE",
          message: "Response did not match expected format.",
          retryable: true,
        },
      },
    };
  }

  const rawWidget = envelope.data.widget ?? null;
  let widget: Widget | null = null;
  let widgetInvalid = false;

  if (rawWidget !== null) {
    const parsedWidget = WidgetSchema.safeParse(rawWidget);
    if (parsedWidget.success) {
      widget = parsedWidget.data;
    } else {
      widgetInvalid = true;
    }
  }

  return {
    widgetInvalid,
    response: {
      request_id: envelope.data.request_id,
      message: envelope.data.message,
      widget,
      error: envelope.data.error ?? null,
    },
  };
}
