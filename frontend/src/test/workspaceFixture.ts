import type { WeekWorkspaceOut } from "../types/api";

export function makeWorkspace(): WeekWorkspaceOut {
  return {
    store: { id: 1, name: "转角奶茶" },
    week: {
      id: 7,
      week_start: "2026-12-21",
      collection_status: "open",
      availability_path: "/availability/token-1",
      schedule_path: null,
      published_version: 0,
      published_at: null,
      draft_updated_at: "2026-12-20T10:00:00",
      is_dirty: false,
    },
    employees: [
      {
        id: 1,
        display_name: "甲",
        is_active: true,
        max_weekly_hours: 1,
      },
      {
        id: 2,
        display_name: "离职员工",
        is_active: false,
        max_weekly_hours: null,
      },
      {
        id: 3,
        display_name: "丙",
        is_active: true,
        max_weekly_hours: null,
      },
    ],
    shift_templates: [
      {
        id: 1,
        name: "早班",
        start_time: "08:00:00",
        end_time: "16:00:00",
        crosses_midnight: false,
        is_active: true,
        sort_order: 1,
        duration_minutes: 480,
      },
      {
        id: 2,
        name: "中班",
        start_time: "10:00:00",
        end_time: "18:00:00",
        crosses_midnight: false,
        is_active: true,
        sort_order: 2,
        duration_minutes: 480,
      },
    ],
    requirements: [
      {
        work_date: "2026-12-21",
        shift_template_id: 1,
        required_count: 2,
      },
      {
        work_date: "2026-12-21",
        shift_template_id: 2,
        required_count: 1,
      },
    ],
    availability: [
      {
        employee_id: 1,
        display_name: "甲",
        submitted: false,
        submitted_at: null,
      },
      {
        employee_id: 3,
        display_name: "丙",
        submitted: true,
        submitted_at: "2026-12-20T09:00:00",
      },
    ],
    draft_assignments: [
      {
        id: 11,
        work_date: "2026-12-21",
        shift_template_id: 2,
        employee_id: 3,
      },
    ],
    validation: {
      blocking_errors: [],
      warnings: [
        {
          code: "UNDERSTAFFED",
          message: "班次人数不足",
          work_date: "2026-12-21",
          shift_template_id: 1,
          employee_id: null,
        },
      ],
      employee_minutes: { "1": 0, "2": 0, "3": 480 },
      staff_counts: [
        {
          work_date: "2026-12-21",
          shift_template_id: 1,
          assigned_count: 0,
        },
        {
          work_date: "2026-12-21",
          shift_template_id: 2,
          assigned_count: 1,
        },
      ],
    },
  };
}
