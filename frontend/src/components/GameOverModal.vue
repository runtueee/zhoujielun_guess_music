<script setup lang="ts">
import { computed } from 'vue'
import type { FinalStats } from '../stores/gameStore'

const props = defineProps<{
  stats: FinalStats
  isCompleted: boolean
  busy?: boolean
}>()

const emit = defineEmits<{ (e: 'restart'): void }>()

const headline = computed(() => (props.isCompleted ? '全 部 通 关' : '游 戏 结 束'))
const subline = computed(() =>
  props.isCompleted
    ? `恭喜！${props.stats.total} 首曲目全部挑战完毕`
    : '生命值已耗尽，再来一局找回手感',
)

const accuracy = computed(() =>
  props.stats.answered ? Math.round((props.stats.correct / props.stats.answered) * 100) : 0,
)

const rows = computed(() => [
  { label: '总积分', value: String(props.stats.score) },
  { label: '最高连胜', value: `×${props.stats.maxCombo}` },
  { label: '答对 / 已挑战', value: `${props.stats.correct} / ${props.stats.answered}` },
  { label: '正确率', value: `${accuracy.value}%` },
])
</script>

<template>
  <Teleport to="body">
    <div class="fixed inset-0 z-50 flex animate-veil items-center justify-center bg-ink/80 px-5">
      <div
        class="w-full max-w-[460px] animate-pop-in border-[1.5px] bg-paper p-7"
        :class="isCompleted ? 'border-ink' : 'border-seal'"
      >
        <p class="kicker text-center" :class="isCompleted ? 'text-ink' : 'text-seal'">
          {{ isCompleted ? 'Clear' : 'Game Over' }}
        </p>
        <h2 class="mt-3 text-center font-serif text-[28px] font-black tracking-[0.14em] text-ink">
          {{ headline }}
        </h2>
        <p class="footnote mt-3 text-center">{{ subline }}</p>

        <div class="rule-double mt-5"></div>

        <div class="mt-1">
          <div
            v-for="row in rows"
            :key="row.label"
            class="flex items-baseline justify-between border-b border-rule py-3.5"
          >
            <span class="label-sm">{{ row.label }}</span>
            <span class="num text-[16px] font-bold text-ink">{{ row.value }}</span>
          </div>
        </div>

        <button type="button" class="btn-ink mt-6" :disabled="busy" @click="emit('restart')">
          再 来 一 局
        </button>
      </div>
    </div>
  </Teleport>
</template>
