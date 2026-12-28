import type {
  EmployeeCreatePayload,
  EmployeeOut,
  EmployeeUpdatePayload,
} from "../types/api";
import { apiFetch } from "./http";

export function listEmployees(
  includeInactive = false,
): Promise<EmployeeOut[]> {
  const query = includeInactive ? "?include_inactive=true" : "";
  return apiFetch<EmployeeOut[]>(`/api/v1/employees${query}`);
}

export function createEmployee(
  payload: EmployeeCreatePayload,
): Promise<EmployeeOut> {
  return apiFetch<EmployeeOut>("/api/v1/employees", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateEmployee(
  employeeId: number,
  payload: EmployeeUpdatePayload,
): Promise<EmployeeOut> {
  return apiFetch<EmployeeOut>(`/api/v1/employees/${employeeId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function resetPersonalCode(
  employeeId: number,
  payload: { personal_code: string },
): Promise<EmployeeOut> {
  return apiFetch<EmployeeOut>(
    `/api/v1/employees/${employeeId}/reset-code`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
  );
}

export function activateEmployee(employeeId: number): Promise<EmployeeOut> {
  return apiFetch<EmployeeOut>(`/api/v1/employees/${employeeId}/activate`, {
    method: "POST",
  });
}

export function deactivateEmployee(employeeId: number): Promise<EmployeeOut> {
  return apiFetch<EmployeeOut>(
    `/api/v1/employees/${employeeId}/deactivate`,
    {
      method: "POST",
    },
  );
}
