import { LeaveHistoryWidget as LeaveHistoryWidgetData } from "../../types/api";

interface Props {
  widget: LeaveHistoryWidgetData;
}

export function LeaveHistoryWidget({ widget }: Props) {
  if (widget.rows.length === 0) {
    return (
      <div className="widget-card" data-testid="leave-history-widget">
        <div className="widget-header">
          <span className="widget-title">Leave History</span>
        </div>
        <p className="empty-note">No leave requests on record.</p>
      </div>
    );
  }

  return (
    <div className="widget-card" data-testid="leave-history-widget">
      <div className="widget-header">
        <span className="widget-title">Leave History</span>
      </div>
      <div className="table-wrap">
        <table className="history-table">
          <thead>
            <tr>
              <th>Type</th>
              <th>Dates</th>
              <th>Days</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {widget.rows.map((row) => (
              <tr key={row.id}>
                <td>{row.leave_type}</td>
                <td>
                  {row.start_date} to {row.end_date}
                </td>
                <td>{row.days}</td>
                <td>
                  <span className={`status-badge status-${row.status}`}>{row.status}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
