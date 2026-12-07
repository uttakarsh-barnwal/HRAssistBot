import { Widget } from "../../types/api";
import { ErrorBoundary } from "../ErrorBoundary";
import { EmployeeProfileWidget } from "./EmployeeProfileWidget";
import { LeaveBalanceWidget } from "./LeaveBalanceWidget";
import { LeaveHistoryWidget } from "./LeaveHistoryWidget";

interface Props {
  widget: Widget | null;
  widgetInvalid?: boolean;
}

const FALLBACK_NODE = (
  <div className="widget-fallback" role="note">
    Couldn&apos;t display this card.
  </div>
);

export function WidgetRenderer({ widget, widgetInvalid = false }: Props) {
  if (widgetInvalid) {
    return FALLBACK_NODE;
  }
  if (!widget) {
    return null;
  }

  return (
    <ErrorBoundary fallback={FALLBACK_NODE}>
      {widget.type === "leave_balance" && <LeaveBalanceWidget widget={widget} />}
      {widget.type === "employee_profile" && <EmployeeProfileWidget widget={widget} />}
      {widget.type === "leave_history" && <LeaveHistoryWidget widget={widget} />}
    </ErrorBoundary>
  );
}
