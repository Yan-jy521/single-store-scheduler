import type {
  PublicScheduleOut,
  WeekWorkspaceOut,
} from "../types/api";
import { apiFetch } from "./http";

export function publishWeek(
  weekId: number,
  payload: { acknowledge_warnings: boolean },
): Promise<WeekWorkspaceOut> {
  return apiFetch<WeekWorkspaceOut>(`/api/v1/weeks/${weekId}/publish`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function resetScheduleLink(
  weekId: number,
): Promise<WeekWorkspaceOut> {
  return apiFetch<WeekWorkspaceOut>(
    `/api/v1/weeks/${weekId}/links/schedule/reset`,
    { method: "POST" },
  );
}

export function getPublicSchedule(token: string): Promise<PublicScheduleOut> {
  return apiFetch<PublicScheduleOut>(
    `/api/public/schedules/${encodeURIComponent(token)}`,
  );
}

export function weekImageUrl(weekId: number): string {
  return `/api/v1/weeks/${weekId}/image`;
}

export function publicScheduleImageUrl(token: string): string {
  return `/api/public/schedules/${encodeURIComponent(token)}/image`;
}
