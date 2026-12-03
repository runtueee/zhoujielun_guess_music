<script setup lang="ts">
import { computed } from 'vue'
import type { AnswerResponse } from '../api'

const props = defineProps<{
  result: AnswerResponse
  /** 是否还有下一题（通关时为 false，按钮文案切换） */
  hasNext: boolean
}>()

const emit = defineEmits<{ (e: 'next'): void }>()

const gained = computed(() => (props.result.is_correct ? 10 * props.result.combo : 0))
</script>

<template>
  <!-- 紧凑反馈条：钉在答题区下方，不把「下一题」推到屏幕外 -->
  <section
    class="mt-3 border-t-[1.5px] pt-3.5"
    :class="result.is_correct ? 'border-ink' : 'border-seal'"
  >
    <div class="flex items-center gap-3.5">
      <span
        class="flex h-10 w-10 shrink-0 animate-stamp items-center justify-center border-[1.5px] font-serif text-[18px] font-bold"
        :class="result.is_correct ? 'border-ink text-ink' : 'border-seal text-seal'"
      >
        {{ result.is_correct ? '对' : '错' }}
      </span>

      <div class="min-w-0 flex-1">
        <div class="flex items-baseline justify-between gap-3">
          <span class="font-serif text-[17px] font-black leading-none">
            {{ result.is_correct ? '答对了' : '答错了' }}
          </span>
          <span v-if="result.is_correct" class="num text-[15px] font-bold text-seal">
            +{{ gained }}
          </span>
          <span v-else class="label-sm">生命 {{ result.lives }}</span>
        </div>
        <p class="mt-1.5 truncate font-serif text-[15px] text-muted">
          正确答案 <span class="font-bold text-ink">{{ result.correct_name }}</span>
        </p>
      </div>
    </div>

    <button type="button" class="btn-ink mt-3 py-2.5 text-[14px]" @click="emit('next')">
      {{ hasNext ? '下 一 题' : '查 看 结 算' }}
    </button>
  </section>
</template>
