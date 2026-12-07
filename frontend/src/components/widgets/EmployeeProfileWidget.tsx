import { EmployeeProfileWidget as EmployeeProfileWidgetData } from "../../types/api";

interface Props {
  widget: EmployeeProfileWidgetData;
}

export function EmployeeProfileWidget({ widget }: Props) {
  return (
    <div className="widget-card" data-testid="employee-profile-widget">
      <div className="widget-header">
        <span className="widget-title">{widget.name}</span>
        <span className="widget-subtitle">{widget.designation}</span>
      </div>
      <dl className="profile-grid">
        <div>
          <dt>Department</dt>
          <dd>{widget.department}</dd>
        </div>
        <div>
          <dt>Location</dt>
          <dd>{widget.location}</dd>
        </div>
        <div>
          <dt>Manager</dt>
          <dd>{widget.manager_name ?? "None"}</dd>
        </div>
        <div>
          <dt>Join Date</dt>
          <dd>{widget.join_date}</dd>
        </div>
        <div>
          <dt>Email</dt>
          <dd>{widget.email}</dd>
        </div>
      </dl>
    </div>
  );
}
