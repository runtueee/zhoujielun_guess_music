import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import {
  api,
  sfxUrl,
  type AnswerResponse,
  type Difficulty,
  type GameMode,
  type QuestionResponse,
} from '../api'

export type Phase = 'idle' | 'loading' | 'answering' | 'revealed' | 'finished'

export interface FinalStats {
  score: number
  maxCombo: number
  correct: number
  answered: number
  total: number
  isCompleted: boolean
}

/** 纯前端音效播放器：每次新建实例，避免上一声未播完被截断。 */
const SFX_VOLUME: Record<'win' | 'lose', number> = {
  win: 0.25,
  lose: 0.25,
}

function playSfx(kind: 'win' | 'lose') {
  try {
    const audio = new Audio(sfxUrl(kind))
    audio.volume = SFX_VOLUME[kind]
    void audio.play().catch(() => {
      /* 浏览器自动播放策略拦截时静默忽略 */
    })
  } catch {
    /* ignore */
  }
}

export const useGameStore = defineStore('game', () => {
  // ---- 配置
  const mode = ref<GameMode>('choice')
  const difficulty = ref<Difficulty>('normal')

  // ---- 会话与题目
  const phase = ref<Phase>('idle')
  const busy = ref(false)
  const error = ref<string | null>(null)
  const sessionId = ref('')
  const questionId = ref('')
  const clipUrl = ref('')
  const durationSec = ref(5)
  const options = ref<string[]>([])
  const progressCurrent = ref(0)

  // ---- 状态
  const lives = ref(3)
  const score = ref(0)
  const combo = ref(0)
  const maxCombo = ref(0)
  const totalSongs = ref(0)
  const correctCount = ref(0)
  const answeredCount = ref(0)

  // ---- 反馈
  const lastResult = ref<AnswerResponse | null>(null)
  const reward = ref<string | null>(null)
  const selectedOption = ref('')
  const soundOn = ref(true)

  const livesMax = 3

  const isChoice = computed(() => mode.value === 'choice')
  const hasNext = computed(() => !(lastResult.value?.is_game_over || lastResult.value?.is_completed))
  const progressText = computed(() => `${progressCurrent.value} / ${totalSongs.value}`)
  const accuracy = computed(() =>
    answeredCount.value ? Math.round((correctCount.value / answeredCount.value) * 100) : 0,
  )
  const finalStats = computed<FinalStats>(() => ({
    score: score.value,
    maxCombo: maxCombo.value,
    correct: correctCount.value,
    answered: answeredCount.value,
    total: totalSongs.value,
    isCompleted: Boolean(lastResult.value?.is_completed),
  }))

  function applyQuestion(question: QuestionResponse) {
    questionId.value = question.question_id
    clipUrl.value = question.clip_url
    durationSec.value = question.duration_sec
    options.value = question.options ?? []
    progressCurrent.value = question.progress.current
    lives.value = question.lives
    score.value = question.score
    combo.value = question.combo
    maxCombo.value = question.max_combo
    totalSongs.value = question.progress.total
    selectedOption.value = ''
  }

  async function startGame() {
    busy.value = true
    error.value = null
    lastResult.value = null
    reward.value = null
    correctCount.value = 0
    answeredCount.value = 0
    phase.value = 'loading'
    try {
      const session = await api.start(mode.value, difficulty.value)
      sessionId.value = session.session_id
      lives.value = session.lives
      score.value = session.score
      combo.value = session.combo
      maxCombo.value = session.max_combo
      totalSongs.value = session.total_songs
      phase.value = 'answering'
      await loadQuestion()
    } catch (err) {
      error.value = (err as Error).message
      phase.value = 'idle'
    } finally {
      busy.value = false
    }
  }

  async function loadQuestion() {
    if (!sessionId.value) return
    busy.value = true
    try {
      const question = await api.question(sessionId.value)
      applyQuestion(question)
      phase.value = 'answering'
    } catch (err) {
      error.value = (err as Error).message
      phase.value = 'finished'
    } finally {
      busy.value = false
    }
  }

  async function submitAnswer(answer: string) {
    const trimmed = answer.trim()
    if (!sessionId.value || !questionId.value || busy.value) return
    if (mode.value === 'input' && !trimmed) return

    busy.value = true
    error.value = null
    selectedOption.value = trimmed
    try {
      const result = await api.answer(sessionId.value, questionId.value, trimmed)
      lastResult.value = result
      answeredCount.value += 1
      if (result.is_correct) correctCount.value += 1
      lives.value = result.lives
      score.value = result.score
      combo.value = result.combo
      maxCombo.value = result.max_combo
      if (soundOn.value) playSfx(result.is_correct ? 'win' : 'lose')
      if (result.unlock_reward) reward.value = result.unlock_reward

      phase.value = 'revealed'
    } catch (err) {
      error.value = (err as Error).message
    } finally {
      busy.value = false
    }
  }

  async function nextQuestion() {
    if (!hasNext.value) {
      phase.value = 'finished'
      return
    }
    lastResult.value = null
    await loadQuestion()
  }

  async function rerollClip() {
    if (!sessionId.value || busy.value) return
    try {
      const result = await api.rerollClip(sessionId.value)
      clipUrl.value = `${result.clip_url}?t=${Date.now()}`
      durationSec.value = result.duration_sec
    } catch (err) {
      error.value = (err as Error).message
    }
  }

  function dismissReward() {
    reward.value = null
  }

  function resetGame() {
    phase.value = 'idle'
    sessionId.value = ''
    questionId.value = ''
    clipUrl.value = ''
    options.value = []
    lives.value = livesMax
    score.value = 0
    combo.value = 0
    maxCombo.value = 0
    correctCount.value = 0
    answeredCount.value = 0
    progressCurrent.value = 0
    lastResult.value = null
    reward.value = null
    error.value = null
  }

  function setMode(value: GameMode) {
    mode.value = value
  }

  function setDifficulty(value: Difficulty) {
    difficulty.value = value
  }

  function toggleSound() {
    soundOn.value = !soundOn.value
  }

  return {
    mode,
    difficulty,
    phase,
    busy,
    error,
    sessionId,
    questionId,
    clipUrl,
    durationSec,
    options,
    progressCurrent,
    lives,
    score,
    combo,
    maxCombo,
    totalSongs,
    correctCount,
    answeredCount,
    lastResult,
    reward,
    selectedOption,
    soundOn,
    livesMax,
    isChoice,
    hasNext,
    progressText,
    accuracy,
    finalStats,
    startGame,
    loadQuestion,
    submitAnswer,
    nextQuestion,
    rerollClip,
    dismissReward,
    resetGame,
    setMode,
    setDifficulty,
    toggleSound,
  }
})
