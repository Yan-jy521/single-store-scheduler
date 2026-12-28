import type {
  ShiftTemplateOut,
  ShiftTemplatePayload,
} from "../types/api";
import { apiFetch } from "./http";

export function listShiftTemplates(
  includeInactive = false,
): Promise<ShiftTemplateOut[]> {
  const query = includeInactive ? "?include_inactive=true" : "";
  return apiFetch<ShiftTemplateOut[]>(
    `/api/v1/shift-templates${query}`,
  );
}

export function createShiftTemplate(
  payload: ShiftTemplatePayload,
): Promise<ShiftTemplateOut> {
  return apiFetch<ShiftTemplateOut>("/api/v1/shift-templates", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateShiftTemplate(
  shiftTemplateId: number,
  payload: Partial<ShiftTemplatePayload>,
): Promise<ShiftTemplateOut> {
  return apiFetch<ShiftTemplateOut>(
    `/api/v1/shift-templates/${shiftTemplateId}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    },
  );
}

export function activateShiftTemplate(
  shiftTemplateId: number,
): Promise<ShiftTemplateOut> {
  return apiFetch<ShiftTemplateOut>(
    `/api/v1/shift-templates/${shiftTemplateId}/activate`,
    { method: "POST" },
  );
}

export function deactivateShiftTemplate(
  shiftTemplateId: number,
): Promise<ShiftTemplateOut> {
  return apiFetch<ShiftTemplateOut>(
    `/api/v1/shift-templates/${shiftTemplateId}/deactivate`,
    { method: "POST" },
  );
}
