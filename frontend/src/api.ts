/** 后端 API 契约层：与 backend/app/schemas/game.py 一一对应。 */

export type GameMode = 'choice' | 'input'
export type Difficulty = 'easy' | 'normal' | 'hard'

export interface StartResponse {
  session_id: string
  total_songs: number
  lives: number
  score: number
  combo: number
  max_combo: number
  mode: GameMode
  difficulty: Difficulty
}

export interface QuestionResponse {
  question_id: string
  clip_url: string
  duration_sec: number
  mode: GameMode
  options: string[] | null
  progress: { current: number; total: number }
  lives: number
  score: number
  combo: number
  max_combo: number
  difficulty: Difficulty
}

export interface AnswerResponse {
  is_correct: boolean
  correct_name: string
  score: number
  combo: number
  max_combo: number
  lives: number
  is_game_over: boolean
  is_completed: boolean
  unlock_reward: string | null
  selected: string
}

export interface RerollResponse {
  clip_url: string
  duration_sec: number
}

export interface HealthResponse {
  status: string
  total_songs: number
  ffmpeg: string | null
  detail: Record<string, unknown>
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  })
  if (!response.ok) {
    let detail = `请求失败（HTTP ${response.status}）`
    try {
      const data = await response.json()
      if (typeof data?.detail === 'string') detail = data.detail
    } catch {
      /* 保持默认错误信息 */
    }
    throw new Error(detail)
  }
  return (await response.json()) as T
}

export const api = {
  start: (mode: GameMode, difficulty: Difficulty) =>
    request<StartResponse>('/api/game/start', {
      method: 'POST',
      body: JSON.stringify({ mode, difficulty }),
    }),

  question: (sessionId: string) =>
    request<QuestionResponse>(`/api/game/question?session_id=${encodeURIComponent(sessionId)}`),

  answer: (sessionId: string, questionId: string, answer: string) =>
    request<AnswerResponse>('/api/game/answer', {
      method: 'POST',
      body: JSON.stringify({ session_id: sessionId, question_id: questionId, answer }),
    }),

  rerollClip: (sessionId: string) =>
    request<RerollResponse>('/api/game/reroll-clip', {
      method: 'POST',
      body: JSON.stringify({ session_id: sessionId }),
    }),

  health: () => request<HealthResponse>('/api/health'),
}

export const sfxUrl = (name: 'win' | 'lose') => `/media/${name}.mp3`
export const videoUrl = (name: 'jackpot1' | 'jackpot2') => `/media/${name}.mp4`
