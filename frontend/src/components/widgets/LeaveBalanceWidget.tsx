import { LeaveBalanceWidget as LeaveBalanceWidgetData } from "../../types/api";

interface Props {
  widget: LeaveBalanceWidgetData;
}

export function LeaveBalanceWidget({ widget }: Props) {
  return (
    <div className="widget-card" data-testid="leave-balance-widget">
      <div className="widget-header">
        <span className="widget-title">Leave Balances</span>
        <span className="widget-total">Total remaining: {widget.total_remaining} days</span>
      </div>
      <div className="balance-list">
        {widget.items.map((item) => {
          const pct = item.quota > 0 ? Math.min(100, Math.round((item.used / item.quota) * 100)) : 0;
          return (
            <div key={item.leave_type} className="balance-item">
              <div className="balance-row">
                <span className="balance-type">{item.leave_type}</span>
                <span className="balance-counts">
                  {item.remaining} remaining ({item.used} / {item.quota} used)
                </span>
              </div>
              <div className="progress-track" role="progressbar" aria-valuenow={item.used} aria-valuemin={0} aria-valuemax={item.quota}>
                <div className="progress-fill" style={{ width: `${pct}%` }} />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
