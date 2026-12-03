<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { api } from './api'
import { useGameStore } from './stores/gameStore'
import HeaderBar from './components/HeaderBar.vue'
import CircularPlayer from './components/CircularPlayer.vue'
import ChoiceBoard from './components/ChoiceBoard.vue'
import InputBoard from './components/InputBoard.vue'
import ResultFeedback from './components/ResultFeedback.vue'
import RewardModal from './components/RewardModal.vue'
import GameOverModal from './components/GameOverModal.vue'

const store = useGameStore()

const librarySize = ref<number | null>(null)
const playerRef = ref<InstanceType<typeof CircularPlayer> | null>(null)

const DIFFICULTIES = [
  { value: 'easy' as const, label: '简单', hint: '10 秒' },
  { value: 'normal' as const, label: '普通', hint: '5 秒' },
  { value: 'hard' as const, label: '地狱', hint: '2 秒' },
]

const MODES = [
  { value: 'choice' as const, label: '选择题', hint: '四选一' },
  { value: 'input' as const, label: '填空题', hint: '打字盲猜' },
]

const revealed = computed(() => store.phase === 'revealed')
const canPlay = computed(() => store.phase === 'answering' || store.phase === 'loading')
const durationHint = computed(() => `${store.durationSec} 秒片段`)
const correctName = computed(() => store.lastResult?.correct_name ?? '')
const pickedAnswer = computed(() => store.lastResult?.selected ?? '')
const issueText = computed(() =>
  store.phase === 'idle' ? '周杰伦猜歌' : `第 ${store.progressCurrent} 题 / 共 ${store.totalSongs}`,
)

function isEditableTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false
  const tag = target.tagName
  return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || target.isContentEditable
}

function onKeydown(event: KeyboardEvent) {
  if (event.isComposing || store.reward) return

  if (event.code === 'Space' && store.phase === 'answering' && !isEditableTarget(event.target)) {
    event.preventDefault()
    void playerRef.value?.toggle()
    return
  }

  if (event.key === 'Enter' && store.phase === 'revealed' && !store.busy) {
    event.preventDefault()
    next()
  }
}

onMounted(async () => {
  window.addEventListener('keydown', onKeydown)
  try {
    const health = await api.health()
    librarySize.value = health.total_songs
  } catch {
    librarySize.value = null
  }
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
})

function start() {
  playerRef.value?.stop()
  void store.startGame()
}

function restart() {
  playerRef.value?.stop()
  store.resetGame()
}

function answer(value: string) {
  playerRef.value?.stop()
  void store.submitAnswer(value)
}

function next() {
  playerRef.value?.stop()
  void store.nextQuestion()
}
</script>

<template>
  <div class="flex h-screen h-[100dvh] flex-col overflow-hidden bg-paper">
    <!-- 报头：品牌 + 期号 + 双规则线 + 工具按钮 -->
    <header class="shrink-0">
      <div class="mx-auto w-full max-w-[560px] px-5 pt-4">
        <div class="flex items-baseline justify-between">
          <span class="font-sans text-[13px] font-bold tracking-[0.34em] text-ink">JAY GUESS</span>
          <span class="label-sm num">{{ issueText }}</span>
        </div>

        <div class="rule-double mt-2"></div>

        <div class="mt-2 flex items-center justify-between gap-3">
          <span class="footnote tracking-kicker text-seal">试听寻曲</span>
          <div class="flex items-center gap-2">
            <button
              type="button"
              class="border px-3.5 py-1.5 text-[11px] font-medium tracking-[0.14em] transition-colors duration-150 ease-[cubic-bezier(0.2,0,0.2,1)]"
              :class="
                store.soundOn
                  ? 'border-seal bg-seal/[0.08] text-seal'
                  : 'border-rule text-faint hover:border-ink hover:text-ink'
              "
              :aria-label="store.soundOn ? '关闭音效' : '开启音效'"
              @click="store.toggleSound()"
            >
              音效 {{ store.soundOn ? '开' : '关' }}
            </button>
            <button
              v-if="store.phase !== 'idle'"
              type="button"
              class="border border-ink px-3.5 py-1.5 text-[11px] font-medium tracking-[0.14em] text-ink transition-colors duration-150 ease-[cubic-bezier(0.2,0,0.2,1)] hover:bg-ink hover:text-paper"
              @click="restart"
            >
              重新开始
            </button>
          </div>
        </div>
      </div>
    </header>

    <main class="mx-auto flex min-h-0 w-full max-w-[560px] flex-1 flex-col px-5">
      <!-- ============ 开始面板：招贴 ============ -->
      <section
        v-if="store.phase === 'idle'"
        class="flex min-h-0 flex-1 animate-fade-up flex-col justify-center overflow-y-auto py-6"
      >
        <h1 class="headline text-[34px]">
          听一段，<br />认出它叫什么
        </h1>
        <p class="label-sm mt-4">Jay Chou Guess Master</p>

        <div class="mt-8 space-y-2 border-y border-rule py-5">
          <p class="footnote">初始 3 点生命值，答错扣 1 点，清零即结束</p>
          <p class="footnote">单题得分 ＝ 10 × 当前连胜，越连越值钱</p>
        </div>

        <div class="mt-7">
          <p class="label-sm">模 式</p>
          <div class="mt-2.5 flex gap-2.5">
            <button
              v-for="item in MODES"
              :key="item.value"
              type="button"
              class="seg"
              :class="store.mode === item.value ? 'seg-on' : 'seg-off'"
              @click="store.setMode(item.value)"
            >
              <span class="block font-serif text-[16px] font-bold">{{ item.label }}</span>
              <span
                class="mt-1 block text-[10px] tracking-wide2"
                :class="store.mode === item.value ? 'text-paper/60' : 'text-faint'"
              >
                {{ item.hint }}
              </span>
            </button>
          </div>
        </div>

        <div class="mt-5">
          <p class="label-sm">难 度</p>
          <div class="mt-2.5 flex gap-2.5">
            <button
              v-for="item in DIFFICULTIES"
              :key="item.value"
              type="button"
              class="seg"
              :class="store.difficulty === item.value ? 'seg-on' : 'seg-off'"
              @click="store.setDifficulty(item.value)"
            >
              <span class="block font-serif text-[16px] font-bold">{{ item.label }}</span>
              <span
                class="mt-1 block text-[10px] tracking-wide2"
                :class="store.difficulty === item.value ? 'text-paper/60' : 'text-faint'"
              >
                {{ item.hint }}
              </span>
            </button>
          </div>
        </div>

        <button type="button" class="btn-ink mt-7 shrink-0" :disabled="store.busy" @click="start">
          {{ store.busy ? '加 载 中' : '开 始 挑 战' }}
        </button>

        <p class="footnote mt-3 shrink-0 text-center">
          <template v-if="librarySize !== null">曲库已就绪，共 {{ librarySize }} 首</template>
          <template v-else>曲库读取中…</template>
        </p>
      </section>

      <!-- ============ 游戏面板 ============ -->
      <section v-else class="flex min-h-0 flex-1 animate-fade-up flex-col pt-4 pb-4">
        <HeaderBar
          class="shrink-0"
          :lives="store.lives"
          :lives-max="store.livesMax"
          :combo="store.combo"
          :score="store.score"
          :current="store.progressCurrent"
          :total="store.totalSongs"
        />

        <p
          v-if="store.error"
          class="mt-3 shrink-0 border-[1.5px] border-seal px-4 py-2.5 font-serif text-[13px] text-seal"
        >
          {{ store.error }}
        </p>

        <template v-if="store.phase === 'loading' && !store.clipUrl">
          <div class="flex flex-1 items-center justify-center">
            <span class="footnote tracking-kicker">正 在 抽 取 题 目</span>
          </div>
        </template>

        <template v-else>
          <CircularPlayer
            ref="playerRef"
            class="shrink-0"
            :clip-url="store.clipUrl"
            :duration-sec="store.durationSec"
            :label="durationHint"
            :track-index="store.progressCurrent"
            :disabled="!canPlay"
            @reroll="store.rerollClip()"
          />

          <!-- 答题区：唯一可能滚动的区域；内容垂直居中，超高时仍可滚 -->
          <div class="min-h-0 flex-1 overflow-y-auto">
            <div class="flex min-h-full flex-col justify-center">
              <ChoiceBoard
                v-if="store.isChoice"
                :options="store.options"
                :revealed="revealed"
                :selected="pickedAnswer"
                :correct-name="correctName"
                :disabled="store.busy || revealed"
                @pick="answer"
              />

              <InputBoard
                v-else
                :revealed="revealed"
                :is-correct="!!store.lastResult?.is_correct"
                :selected="pickedAnswer"
                :disabled="store.busy || revealed"
                :question-key="store.questionId"
                @pick="answer"
              />
            </div>
          </div>

          <ResultFeedback
            v-if="revealed && store.lastResult"
            class="shrink-0"
            :result="store.lastResult"
            :has-next="store.hasNext"
            @next="next"
          />
        </template>
      </section>
    </main>

    <!-- 连胜彩蛋 -->
    <RewardModal v-if="store.reward" :reward="store.reward" @close="store.dismissReward()" />

    <!-- 结算 -->
    <GameOverModal
      v-if="store.phase === 'finished' && !store.reward"
      :stats="store.finalStats"
      :is-completed="store.finalStats.isCompleted"
      :busy="store.busy"
      @restart="start"
    />
  </div>
</template>
