<script setup lang="ts">
import { onBeforeUnmount, onMounted } from 'vue'

const props = defineProps<{
  options: string[]
  revealed: boolean
  selected: string
  correctName: string
  disabled?: boolean
}>()

const emit = defineEmits<{ (e: 'pick', value: string): void }>()

const CN_NUMERALS = ['一', '二', '三', '四', '五', '六']

type TrackState = 'idle' | 'correct' | 'wrong' | 'dim'

function stateOf(option: string): TrackState {
  if (!props.revealed) return 'idle'
  if (option === props.correctName) return 'correct'
  if (option === props.selected) return 'wrong'
  return 'dim'
}

function classesFor(state: TrackState) {
  switch (state) {
    case 'correct':
      return 'track-correct'
    case 'wrong':
      return 'track-wrong'
    case 'dim':
      return 'track-dim'
    default:
      return ''
  }
}

function pick(option: string) {
  if (props.disabled || props.revealed) return
  emit('pick', option)
}

function onKeydown(event: KeyboardEvent) {
  if (props.disabled || props.revealed) return
  const index = Number(event.key)
  if (index >= 1 && index <= props.options.length) {
    event.preventDefault()
    pick(props.options[index - 1])
  }
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <section class="border-t border-dashed border-rule">
    <button
      v-for="(option, index) in options"
      :key="`${index}-${option}`"
      type="button"
      class="track"
      :class="classesFor(stateOf(option))"
      :disabled="disabled || revealed"
      @click="pick(option)"
    >
      <span class="track-idx">{{ CN_NUMERALS[index] ?? index + 1 }}</span>
      <span class="track-name">{{ option }}</span>

      <svg
        v-if="stateOf(option) === 'correct'"
        viewBox="0 0 24 24"
        class="ml-auto h-4 w-4 self-center"
        fill="none"
      >
        <path d="m4.5 12.5 5 5 10-11" stroke="#FBF9F3" stroke-width="2.2" stroke-linecap="round" />
      </svg>
      <svg
        v-else-if="stateOf(option) === 'wrong'"
        viewBox="0 0 24 24"
        class="ml-auto h-4 w-4 self-center"
        fill="none"
      >
        <path d="M6 6l12 12M18 6 6 18" stroke="#FBF9F3" stroke-width="2.2" stroke-linecap="round" />
      </svg>
    </button>

    <p class="footnote mt-3 mb-1 text-center">点击作答，或按数字键 1–4</p>
  </section>
</template>
