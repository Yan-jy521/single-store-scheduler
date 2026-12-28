import type {
  RequirementInput,
  WeekOut,
  WeekSummary,
  WeekWorkspaceOut,
} from "../types/api";
import { apiFetch } from "./http";

export function listWeeks(): Promise<WeekSummary[]> {
  return apiFetch<WeekSummary[]>("/api/v1/weeks");
}

export function createWeek(weekStart: string): Promise<WeekOut> {
  return apiFetch<WeekOut>("/api/v1/weeks", {
    method: "POST",
    body: JSON.stringify({ week_start: weekStart }),
  });
}

export function getWeek(weekId: number): Promise<WeekWorkspaceOut> {
  return apiFetch<WeekWorkspaceOut>(`/api/v1/weeks/${weekId}`);
}

export function saveRequirements(
  weekId: number,
  payload: { items: RequirementInput[] },
): Promise<WeekWorkspaceOut> {
  return apiFetch<WeekWorkspaceOut>(
    `/api/v1/weeks/${weekId}/requirements`,
    {
      method: "PUT",
      body: JSON.stringify(payload),
    },
  );
}

export function openCollection(weekId: number): Promise<WeekWorkspaceOut> {
  return apiFetch<WeekWorkspaceOut>(
    `/api/v1/weeks/${weekId}/collection/open`,
    { method: "POST" },
  );
}

export function lockCollection(weekId: number): Promise<WeekWorkspaceOut> {
  return apiFetch<WeekWorkspaceOut>(
    `/api/v1/weeks/${weekId}/collection/lock`,
    { method: "POST" },
  );
}

export function resetAvailabilityLink(
  weekId: number,
): Promise<WeekWorkspaceOut> {
  return apiFetch<WeekWorkspaceOut>(
    `/api/v1/weeks/${weekId}/links/availability/reset`,
    { method: "POST" },
  );
}

export function generateDraft(
  weekId: number,
  payload: { mode: "replace" | "fill_gaps" },
): Promise<WeekWorkspaceOut> {
  return apiFetch<WeekWorkspaceOut>(
    `/api/v1/weeks/${weekId}/schedule/generate`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
  );
}

export function addAssignment(
  weekId: number,
  payload: {
    work_date: string;
    shift_template_id: number;
    employee_id: number;
  },
): Promise<WeekWorkspaceOut> {
  return apiFetch<WeekWorkspaceOut>(
    `/api/v1/weeks/${weekId}/assignments`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
  );
}

export function removeAssignment(
  weekId: number,
  assignmentId: number,
): Promise<void> {
  return apiFetch<void>(
    `/api/v1/weeks/${weekId}/assignments/${assignmentId}`,
    { method: "DELETE" },
  );
}

export function copyPrevious(weekId: number): Promise<WeekWorkspaceOut> {
  return apiFetch<WeekWorkspaceOut>(
    `/api/v1/weeks/${weekId}/copy-previous`,
    { method: "POST" },
  );
}
