export interface ManagerMe {
  manager_id: number;
  username: string;
  store_id: number;
  store_name: string;
}

export interface StoreOut {
  id: number;
  name: string;
}

export interface LoginPayload {
  username: string;
  password: string;
}

export interface RegisterPayload {
  invite_code?: string;
  username: string;
  password: string;
  store_name: string;
}

export interface AuthConfig {
  require_invite: boolean;
}

export interface EmployeeOut {
  id: number;
  display_name: string;
  is_active: boolean;
  max_weekly_hours: number | null;
}

export interface EmployeeCreatePayload {
  display_name: string;
  personal_code: string;
  max_weekly_hours: number | null;
}

export interface EmployeeUpdatePayload {
  display_name: string;
  max_weekly_hours: number | null;
}

export interface ShiftTemplateOut {
  id: number;
  name: string;
  start_time: string;
  end_time: string;
  crosses_midnight: boolean;
  is_active: boolean;
  sort_order: number;
  duration_minutes: number;
}

export interface ShiftTemplatePayload {
  name: string;
  start_time: string;
  end_time: string;
  crosses_midnight: boolean;
  sort_order: number;
}

export type CollectionStatus = "open" | "locked";

export interface WeekSummary {
  id: number;
  week_start: string;
  collection_status: CollectionStatus;
  has_draft: boolean;
  published_version: number;
  published_at: string | null;
  draft_updated_at: string | null;
}

export interface WeekOut {
  id: number;
  week_start: string;
  collection_status: CollectionStatus;
  availability_path: string | null;
  schedule_path: string | null;
  published_version: number;
  published_at: string | null;
  draft_updated_at: string | null;
  is_dirty: boolean;
}

export interface RequirementOut {
  work_date: string;
  shift_template_id: number;
  required_count: number;
}

export interface RequirementInput {
  work_date: string;
  shift_template_id: number;
  required_count: number;
}

export interface AvailabilityStatusOut {
  employee_id: number;
  display_name: string;
  submitted: boolean;
  submitted_at: string | null;
}

export interface DraftAssignmentOut {
  id: number;
  work_date: string;
  shift_template_id: number;
  employee_id: number;
}

export interface IssueOut {
  code: string;
  message: string;
  work_date: string | null;
  shift_template_id: number | null;
  employee_id: number | null;
}

export interface StaffCountOut {
  work_date: string;
  shift_template_id: number;
  assigned_count: number;
}

export interface ValidationOut {
  blocking_errors: IssueOut[];
  warnings: IssueOut[];
  employee_minutes: Record<string, number>;
  staff_counts: StaffCountOut[];
}

export interface WeekWorkspaceOut {
  store: StoreOut;
  week: WeekOut;
  employees: EmployeeOut[];
  shift_templates: ShiftTemplateOut[];
  requirements: RequirementOut[];
  availability: AvailabilityStatusOut[];
  draft_assignments: DraftAssignmentOut[];
  validation: ValidationOut | null;
}

export interface PublicShift {
  id: number;
  name: string;
  start_time: string;
  end_time: string;
  crosses_midnight: boolean;
  duration_minutes: number;
}

export interface PublicEmployee {
  id: number;
  display_name: string;
}

export interface PublicAvailabilityMeta {
  store_name: string;
  week_start: string;
  week_end: string;
  locked: boolean;
  shifts: PublicShift[];
  employees: PublicEmployee[];
}

export interface AvailabilitySlot {
  date: string;
  shift_template_id: number;
  available: boolean;
}

export interface AvailabilityAccessPayload {
  employee_id: number;
  personal_code: string;
}

export interface AvailabilityForm {
  store_name: string;
  week_start: string;
  week_end: string;
  locked: boolean;
  employee_id: number;
  display_name: string;
  shifts: PublicShift[];
  slots: AvailabilitySlot[];
  submitted: boolean;
  submitted_at: string | null;
}

export interface AvailabilitySubmissionOut {
  employee_id: number;
  display_name: string;
  submitted_at: string;
  slots: AvailabilitySlot[];
}

export interface PublicScheduleEmployeeRef {
  employee_id: number;
  display_name: string;
}

export interface PublicScheduleShift {
  shift_template_id: number;
  name: string;
  start_time: string;
  end_time: string;
  crosses_midnight: boolean;
  employees: PublicScheduleEmployeeRef[];
}

export interface PublicScheduleDay {
  date: string;
  shifts: PublicScheduleShift[];
}

export interface PublicScheduleAssignment {
  date: string;
  shift_template_id: number;
  shift_name: string;
  start_time: string;
  end_time: string;
  crosses_midnight: boolean;
}

export interface PublicScheduleEmployee {
  employee_id: number;
  display_name: string;
  total_minutes: number;
  assignments: PublicScheduleAssignment[];
}

export interface PublicScheduleOut {
  store_name: string;
  week_start: string;
  version: number;
  published_at: string;
  days: PublicScheduleDay[];
  employees: PublicScheduleEmployee[];
}
