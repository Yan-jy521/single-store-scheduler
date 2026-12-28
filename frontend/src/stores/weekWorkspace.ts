import { defineStore } from "pinia";

import {
  addAssignment as addAssignmentApi,
  copyPrevious as copyPreviousApi,
  generateDraft,
  getWeek,
  removeAssignment as removeAssignmentApi,
} from "../api/weeks";
import type { WeekWorkspaceOut } from "../types/api";

export const useWeekWorkspaceStore = defineStore("weekWorkspace", {
  state: () => ({
    workspace: null as WeekWorkspaceOut | null,
    loading: false,
    error: "",
  }),

  actions: {
    replaceWorkspace(workspace: WeekWorkspaceOut) {
      this.workspace = workspace;
      this.error = "";
    },

    async load(weekId: number) {
      this.loading = true;
      this.error = "";
      try {
        this.workspace = await getWeek(weekId);
      } catch (error) {
        this.workspace = null;
        throw error;
      } finally {
        this.loading = false;
      }
    },

    async generate(weekId: number, mode: "replace" | "fill_gaps") {
      const workspace = await generateDraft(weekId, { mode });
      this.replaceWorkspace(workspace);
    },

    async addAssignment(
      weekId: number,
      payload: {
        work_date: string;
        shift_template_id: number;
        employee_id: number;
      },
    ) {
      const workspace = await addAssignmentApi(weekId, payload);
      this.replaceWorkspace(workspace);
    },

    async removeAssignment(weekId: number, assignmentId: number) {
      await removeAssignmentApi(weekId, assignmentId);
      await this.load(weekId);
    },

    async copyPrevious(weekId: number) {
      const workspace = await copyPreviousApi(weekId);
      this.replaceWorkspace(workspace);
    },
  },
});
