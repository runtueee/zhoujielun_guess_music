<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'

const props = defineProps<{
  clipUrl: string
  durationSec: number
  label: string
  /** 当前题目序号，印在黑胶中心标签上（不剧透，仅进度感） */
  trackIndex?: number | null
  disabled?: boolean
}>()

const emit = defineEmits<{ (e: 'reroll'): void }>()

const audio = ref<HTMLAudioElement | null>(null)
const playing = ref(false)
const elapsed = ref(0)
const failed = ref(false)
let frame = 0

// 盘面 viewBox 152×152，进度环半径 72
const DISC_RADIUS = 72
const CIRCUMFERENCE = 2 * Math.PI * DISC_RADIUS

const trackLabel = computed(() =>
  props.trackIndex ? String(props.trackIndex).padStart(2, '0') : '—',
)

const effectiveDuration = computed(() => {
  const real = audio.value?.duration
  if (real && Number.isFinite(real) && real > 0.3) return real
  return Math.max(props.durationSec, 1)
})

const progress = computed(() =>
  Math.min(elapsed.value / Math.max(effectiveDuration.value, 0.1), 1),
)
const dashOffset = computed(() => CIRCUMFERENCE * (1 - progress.value))

const rotorStyle = computed(() => ({
  transformBox: 'fill-box' as const,
  transformOrigin: 'center' as const,
  animationPlayState: playing.value ? ('running' as const) : ('paused' as const),
}))

function stopFrame() {
  if (frame) {
    cancelAnimationFrame(frame)
    frame = 0
  }
}

function tick() {
  const node = audio.value
  if (!node || node.paused) return
  elapsed.value = node.currentTime
  frame = requestAnimationFrame(tick)
}

function teardown() {
  stopFrame()
  const node = audio.value
  if (node) {
    node.pause()
    node.removeAttribute('src')
    node.load()
  }
  audio.value = null
  playing.value = false
  elapsed.value = 0
  failed.value = false
}

function ensureAudio(): HTMLAudioElement {
  if (audio.value) return audio.value
  const node = new Audio(props.clipUrl)
  node.preload = 'auto'
  node.addEventListener('ended', () => {
    playing.value = false
    elapsed.value = 0
    stopFrame()
  })
  node.addEventListener('error', () => {
    playing.value = false
    failed.value = true
    stopFrame()
  })
  audio.value = node
  return node
}

async function toggle() {
  if (props.disabled || !props.clipUrl) return
  const node = ensureAudio()

  if (playing.value) {
    node.pause()
    playing.value = false
    stopFrame()
    return
  }

  const total = effectiveDuration.value
  if (node.currentTime >= total - 0.08) node.currentTime = 0

  try {
    await node.play()
    playing.value = true
    failed.value = false
    tick()
  } catch {
    failed.value = true
  }
}

function reroll() {
  teardown()
  emit('reroll')
}

watch(
  () => props.clipUrl,
  () => teardown(),
)

onBeforeUnmount(teardown)

defineExpose({ stop: teardown, toggle })
</script>

<template>
  <section class="flex flex-col items-center pt-5 pb-3">
    <!-- 核心：黑胶盘。盘面旋转，金环走进度，中心标签静止 -->
    <button
      type="button"
      class="relative block h-[clamp(124px,18vh,158px)] w-[clamp(124px,18vh,158px)] drop-shadow-[0_2px_7px_rgba(22,21,26,0.22)] transition-transform duration-200 ease-[cubic-bezier(0.2,0,0.2,1)] active:scale-[0.98] disabled:cursor-not-allowed"
      :disabled="disabled || !clipUrl"
      :aria-label="playing ? '暂停试听' : '播放试听片段'"
      @click="toggle"
    >
      <svg viewBox="0 0 152 152" class="h-full w-full">
        <defs>
          <radialGradient id="jayVinyl" cx="34%" cy="26%">
            <stop offset="0%" stop-color="#3C3C43" />
            <stop offset="100%" stop-color="#08080A" />
          </radialGradient>
          <path id="jayVinylRing" d="M 76 20 A 56 56 0 1 1 75.99 20" fill="none" />
        </defs>

        <!-- 盘体 -->
        <circle cx="76" cy="76" r="72" fill="url(#jayVinyl)" />

        <!-- 旋转层：纹路 + 环形字 + 偏心金点 -->
        <g class="animate-spin-disc" :style="rotorStyle">
          <g fill="none" stroke="#ffffff" stroke-opacity="0.055" stroke-width="0.6">
            <circle cx="76" cy="76" r="66" />
            <circle cx="76" cy="76" r="61" />
            <circle cx="76" cy="76" r="56" />
            <circle cx="76" cy="76" r="51" />
            <circle cx="76" cy="76" r="46" />
            <circle cx="76" cy="76" r="41" />
            <circle cx="76" cy="76" r="36" />
          </g>
          <text
            font-size="6.4"
            letter-spacing="2.5"
            fill="#ffffff"
            fill-opacity="0.3"
            font-family="'Avenir Next Condensed', sans-serif"
          >
            <textPath href="#jayVinylRing" startOffset="0">
              JAY CHOU · SIDE A · JAY GUESS · JAY CHOU · SIDE A · JAY GUESS ·
            </textPath>
          </text>
          <circle cx="76" cy="16" r="1.5" fill="#D8A94C" fill-opacity="0.9" />
        </g>

        <!-- 播放进度环（静止，从 12 点方向顺时针走满） -->
        <circle
          cx="76"
          cy="76"
          r="72"
          fill="none"
          stroke="#D8A94C"
          stroke-width="1.6"
          stroke-linecap="round"
          :stroke-dasharray="CIRCUMFERENCE"
          :stroke-dashoffset="dashOffset"
          transform="rotate(-90 76 76)"
        />

        <!-- 中心标签（静止） -->
        <circle cx="76" cy="76" r="25" fill="#D8A94C" />
        <circle cx="76" cy="76" r="25" fill="none" stroke="#B98A2E" stroke-width="0.5" />
        <circle cx="76" cy="76" r="2.2" fill="#1C1C20" />
        <text
          x="76"
          y="66"
          text-anchor="middle"
          font-size="6"
          letter-spacing="1.4"
          fill="#5A4310"
          font-family="'Avenir Next Condensed', sans-serif"
        >
          TRACK
        </text>
        <text
          x="76"
          y="89"
          text-anchor="middle"
          font-size="18"
          font-weight="700"
          fill="#0E0E10"
          font-family="'Avenir Next Condensed', sans-serif"
        >
          {{ trackLabel }}
        </text>
      </svg>
    </button>

    <!-- 状态行 -->
    <div class="mt-3 flex items-center gap-2">
      <svg v-if="!playing" viewBox="0 0 24 24" class="h-3 w-3" fill="#16151A">
        <path d="M8 5.2v13.6L19 12z" />
      </svg>
      <svg v-else viewBox="0 0 24 24" class="h-3 w-3" fill="#A8341C">
        <rect x="6.5" y="5" width="3.8" height="14" />
        <rect x="13.7" y="5" width="3.8" height="14" />
      </svg>
      <span class="label-sm" :class="playing ? 'text-seal' : 'text-muted'">
        {{ playing ? '正在播放' : '点击试听' }}，{{ label }}
      </span>
    </div>

    <p v-if="failed" class="mt-2 font-serif text-[12px] text-seal">
      音频加载失败，请点“换一段音频”重试
    </p>

    <!-- 重新切片 -->
    <button type="button" class="btn-quiet mt-3.5" :disabled="disabled" @click="reroll">
      <span class="mr-1.5 text-seal">※</span>听不清？换一段音频<span class="ml-1.5 text-seal">※</span>
    </button>
  </section>
</template>
