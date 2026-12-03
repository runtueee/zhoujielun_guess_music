<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'

const props = defineProps<{
  revealed: boolean
  isCorrect: boolean
  selected: string
  disabled?: boolean
  questionKey: string
}>()

const emit = defineEmits<{ (e: 'pick', value: string): void }>()

const value = ref('')
const inputRef = ref<HTMLInputElement | null>(null)

const isCorrect = computed(() => props.revealed && props.isCorrect)

watch(
  () => props.questionKey,
  async () => {
    value.value = ''
    await nextTick()
    inputRef.value?.focus()
  },
)

function submit() {
  if (props.disabled || props.revealed) return
  const text = value.value.trim()
  if (!text) return
  emit('pick', text)
}

function onEnter(event: KeyboardEvent) {
  if (event.isComposing) return
  submit()
}

async function focus() {
  await nextTick()
  inputRef.value?.focus()
}

focus()
defineExpose({ focus })
</script>

<template>
  <section class="flex flex-col items-center pt-6">
    <!-- 只有一条下划线，像在稿纸上填空 -->
    <input
      ref="inputRef"
      v-model="value"
      type="text"
      inputmode="text"
      autocomplete="off"
      autocapitalize="off"
      spellcheck="false"
      placeholder="输入歌名、全拼或首字母"
      class="w-full border-b-[1.5px] bg-transparent px-2 py-3 text-center font-serif text-[24px] font-bold tracking-wide text-ink transition-colors duration-150 ease-[cubic-bezier(0.2,0,0.2,1)] placeholder:font-sans placeholder:text-[13px] placeholder:font-normal placeholder:tracking-wide2 placeholder:text-faint focus:outline-none disabled:opacity-80"
      :class="
        revealed
          ? isCorrect
            ? 'border-ink'
            : 'border-seal text-seal'
          : 'border-ink/45 focus:border-seal'
      "
      :disabled="disabled || revealed"
      @keydown.enter.prevent="onEnter"
    />

    <div class="mt-2.5 flex h-5 items-center">
      <span v-if="!revealed" class="footnote">支持简拼 qlx、全拼 qilixiang、同音字容错</span>
      <span v-else-if="isCorrect" class="footnote text-ink">答案正确</span>
      <span v-else class="footnote text-seal">你的答案：{{ selected || '（空）' }}</span>
    </div>

    <button
      v-if="!revealed"
      type="button"
      class="btn-ink mt-4"
      :disabled="disabled || !value.trim()"
      @click="submit"
    >
      提 交 答 案
    </button>
  </section>
</template>
