<script setup>
import { onMounted } from "vue";
import AssistantPanel from "../components/AssistantPanel.vue";
import { useTravelStore } from "../stores/travel";
const travel = useTravelStore();
onMounted(() => travel.initialize(false));
</script>
<template>
  <main class="mx-auto max-w-6xl px-4 py-6 sm:px-8 sm:py-10">
    <AssistantPanel expanded />
  </main>
</template>
