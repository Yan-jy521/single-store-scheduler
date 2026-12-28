import type {
  AvailabilityAccessPayload,
  AvailabilityForm,
  AvailabilitySlot,
  AvailabilitySubmissionOut,
  PublicAvailabilityMeta,
} from "../types/api";
import { apiFetch } from "./http";

export function getAvailabilityMeta(
  token: string,
): Promise<PublicAvailabilityMeta> {
  return apiFetch<PublicAvailabilityMeta>(
    `/api/public/availability/${encodeURIComponent(token)}`,
  );
}

export function loadAvailability(
  token: string,
  payload: AvailabilityAccessPayload,
): Promise<AvailabilityForm> {
  return apiFetch<AvailabilityForm>(
    `/api/public/availability/${encodeURIComponent(token)}/load`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
  );
}

export function saveAvailability(
  token: string,
  payload: AvailabilityAccessPayload & { slots: AvailabilitySlot[] },
): Promise<AvailabilitySubmissionOut> {
  return apiFetch<AvailabilitySubmissionOut>(
    `/api/public/availability/${encodeURIComponent(token)}/responses`,
    {
      method: "PUT",
      body: JSON.stringify(payload),
    },
  );
}
