<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { videoUrl } from '../api'

const props = defineProps<{ reward: string }>()
const emit = defineEmits<{ (e: 'close'): void }>()

const videoRef = ref<HTMLVideoElement | null>(null)
const blocked = ref(false)

const comboText = computed(() => (props.reward === 'jackpot2' ? '20' : '10'))
const title = computed(() => (props.reward === 'jackpot2' ? '神 级 连 击' : '火 热 连 击'))
const src = computed(() => videoUrl(props.reward === 'jackpot2' ? 'jackpot2' : 'jackpot1'))

onMounted(async () => {
  const node = videoRef.value
  if (!node) return
  try {
    node.currentTime = 0
    await node.play()
  } catch {
    // 浏览器自动播放策略可能拦截带声音的视频，退化为手动播放
    blocked.value = true
  }
})
</script>

<template>
  <Teleport to="body">
    <div class="fixed inset-0 z-50 flex animate-veil items-center justify-center bg-ink/80 px-5">
      <div class="w-full max-w-[540px] animate-pop-in border-[1.5px] border-ink bg-paper p-6">
        <p class="kicker text-center">{{ comboText }} 连 击</p>
        <h2 class="mt-2.5 text-center font-serif text-[26px] font-black tracking-[0.12em] text-ink">
          {{ title }}
        </h2>

        <div class="rule-double mt-4"></div>

        <p class="footnote mt-3 text-center">连续答对 {{ comboText }} 题，奖励短片已解锁</p>

        <video
          ref="videoRef"
          class="mt-5 w-full border border-ink bg-vinyl"
          :src="src"
          playsinline
          controls
          preload="auto"
        />

        <p v-if="blocked" class="footnote mt-2 text-center">点击视频播放按钮即可观看</p>

        <button type="button" class="btn-ink mt-5" @click="emit('close')">继 续 挑 战</button>
      </div>
    </div>
  </Teleport>
</template>
