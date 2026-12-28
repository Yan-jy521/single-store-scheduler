<script setup lang="ts">
import { ref } from "vue";

import { copyText } from "../utils/clipboard";

const props = withDefaults(
  defineProps<{
    text: string;
    label: string;
    copiedLabel?: string;
    buttonClass?: string;
  }>(),
  {
    copiedLabel: "已复制",
    buttonClass: "",
  },
);

const state = ref<"idle" | "copied" | "failed">("idle");

async function copy() {
  try {
    await copyText(props.text);
    state.value = "copied";
    window.setTimeout(() => {
      if (state.value === "copied") state.value = "idle";
    }, 1800);
  } catch {
    state.value = "failed";
  }
}
</script>

<template>
  <button
    type="button"
    class="secondary-button"
    :class="buttonClass"
    :disabled="!text"
    @click="copy"
  >
    {{
      state === "copied"
        ? copiedLabel
        : state === "failed"
          ? "复制失败"
          : label
    }}
  </button>
</template>
