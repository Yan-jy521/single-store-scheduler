import { defineStore } from "pinia";

import {
  getMe,
  loginManager,
  logoutManager,
  registerManager,
  updateStore,
} from "../api/auth";
import { ApiError } from "../api/http";
import type {
  LoginPayload,
  ManagerMe,
  RegisterPayload,
} from "../types/api";

export const useAuthStore = defineStore("auth", {
  state: () => ({
    manager: null as ManagerMe | null,
    initialized: false,
    loading: false,
  }),

  getters: {
    isAuthenticated: (state) => state.manager !== null,
  },

  actions: {
    async loadMe(): Promise<void> {
      try {
        this.manager = await getMe();
      } catch (error) {
        if (error instanceof ApiError && [401, 403].includes(error.status)) {
          this.manager = null;
        } else {
          throw error;
        }
      } finally {
        this.initialized = true;
      }
    },

    async login(payload: LoginPayload): Promise<void> {
      this.loading = true;
      try {
        this.manager = await loginManager(payload);
        this.initialized = true;
      } finally {
        this.loading = false;
      }
    },

    async register(payload: RegisterPayload): Promise<void> {
      this.loading = true;
      try {
        this.manager = await registerManager(payload);
        this.initialized = true;
      } finally {
        this.loading = false;
      }
    },

    async logout(): Promise<void> {
      this.loading = true;
      try {
        await logoutManager();
      } finally {
        this.manager = null;
        this.initialized = true;
        this.loading = false;
      }
    },

    async renameStore(name: string): Promise<void> {
      const store = await updateStore({ name });
      if (this.manager) {
        this.manager = { ...this.manager, store_name: store.name };
      }
    },
  },
});
