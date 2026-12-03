<script setup lang="ts">
import { computed, ref, watch } from 'vue'

const props = defineProps<{
  lives: number
  livesMax: number
  combo: number
  score: number
  current: number
  total: number
}>()

const stamp = ref(false)
watch(
  () => props.combo,
  (next, prev) => {
    if (next >= 2 && next !== prev) {
      stamp.value = false
      window.requestAnimationFrame(() => {
        stamp.value = true
        window.setTimeout(() => (stamp.value = false), 480)
      })
    }
  },
)

const hearts = computed(() =>
  Array.from({ length: props.livesMax }, (_, index) => index < props.lives),
)
const comboActive = computed(() => props.combo >= 2)
</script>

<template>
  <div class="flex items-center justify-between border-b border-rule pb-2.5">
    <!-- 生命值 -->
    <div class="flex items-center gap-1.5" aria-label="生命值">
      <svg
        v-for="(alive, index) in hearts"
        :key="index"
        viewBox="0 0 24 24"
        class="h-4 w-4 transition-opacity duration-200"
      >
        <path
          d="M12 20.4 4.9 13.3a4.7 4.7 0 0 1 6.7-6.6l.4.4.4-.4a4.7 4.7 0 0 1 6.7 6.6Z"
          :fill="alive ? '#A8341C' : 'none'"
          :stroke="alive ? '#A8341C' : '#C4BCA9'"
          stroke-width="1.6"
          stroke-linejoin="round"
        />
        <path
          v-if="!alive"
          d="M12.2 8.6 10.8 12l1.8 1.5-1.1 3.1"
          fill="none"
          stroke="#C4BCA9"
          stroke-width="1.1"
          stroke-linecap="round"
        />
      </svg>
    </div>

    <!-- 连胜 -->
    <div class="flex items-baseline gap-2">
      <span class="label-sm">连胜</span>
      <span
        class="num text-[17px] font-bold leading-none transition-colors duration-200"
        :class="[comboActive ? 'text-seal' : 'text-faint', stamp ? 'animate-stamp' : '']"
      >
        ×{{ combo }}
      </span>
    </div>

    <!-- 积分与进度 -->
    <div class="flex items-baseline gap-3">
      <span class="flex items-baseline gap-1">
        <span class="num text-[17px] font-bold leading-none">{{ score }}</span>
        <span class="label-sm">分</span>
      </span>
      <span class="text-rule">|</span>
      <span class="num text-[12px] text-muted">{{ current }} / {{ total }}</span>
    </div>
  </div>
</template>
