import type {
  AuthConfig,
  LoginPayload,
  ManagerMe,
  RegisterPayload,
  StoreOut,
} from "../types/api";
import { apiFetch } from "./http";

export function registerManager(payload: RegisterPayload): Promise<ManagerMe> {
  return apiFetch<ManagerMe>("/api/v1/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getAuthConfig(): Promise<AuthConfig> {
  return apiFetch<AuthConfig>("/api/v1/auth/config");
}

export function loginManager(payload: LoginPayload): Promise<ManagerMe> {
  return apiFetch<ManagerMe>("/api/v1/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function logoutManager(): Promise<void> {
  return apiFetch<void>("/api/v1/auth/logout", { method: "POST" });
}

export function getMe(): Promise<ManagerMe> {
  return apiFetch<ManagerMe>("/api/v1/me");
}

export function updateStore(payload: { name: string }): Promise<StoreOut> {
  return apiFetch<StoreOut>("/api/v1/store", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}
