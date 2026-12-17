<template>
  <div
    aria-hidden="true"
    data-testid="destination-skeleton"
    class="destination-skeleton flex min-w-0 flex-col overflow-hidden rounded-xl border border-gray-200 bg-surface shadow-card"
  >
    <div class="skeleton-block h-36 w-full 2xl:h-44" />
    <div class="flex flex-1 flex-col p-3">
      <div class="skeleton-block h-5 w-2/3 rounded-md" />
      <div class="skeleton-block mt-1 h-7 w-1/2 rounded-md" />
      <div class="my-3 space-y-1.5">
        <div v-for="n in 3" :key="n" class="flex h-5 items-center gap-2">
          <div class="skeleton-block h-3 w-3 shrink-0 rounded-sm" />
          <div
            class="skeleton-block h-3 rounded"
            :class="n === 3 ? 'w-4/5' : 'w-2/3'"
          />
        </div>
      </div>
      <div class="mt-auto flex gap-2">
        <div class="h-9 flex-1 rounded-xl bg-accent-soft" />
        <div class="skeleton-block h-9 w-9 shrink-0 rounded-full" />
      </div>
    </div>
  </div>
</template>

<style scoped>
.skeleton-block {
  background-color: #eeece9;
}
.destination-skeleton {
  position: relative;
}
.destination-skeleton::after {
  content: "";
  position: absolute;
  inset: 0;
  background: linear-gradient(
    100deg,
    transparent 20%,
    rgb(255 255 255 / 65%) 50%,
    transparent 80%
  );
  transform: translateX(-100%);
  animation: skeleton-shimmer 1.8s ease-in-out infinite;
  pointer-events: none;
}
@keyframes skeleton-shimmer {
  to {
    transform: translateX(100%);
  }
}
@media (prefers-reduced-motion: reduce) {
  .destination-skeleton::after {
    animation: none;
    background: none;
  }
}
</style>
