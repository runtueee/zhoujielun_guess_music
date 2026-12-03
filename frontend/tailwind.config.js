/** @type {import('tailwindcss').Config} */
// 设计语言：铅字报（Editorial / Letterpress）× 黑胶内页（Vinyl）
// 原则 —— 暖纸白纸面、墨色字、印泥红与琥珀金各只做一件事、衬线标题、窄体数字。
export default {
  content: ['./index.html', './src/**/*.{vue,js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        // 纸面层级
        paper: { DEFAULT: '#FBF9F3', deep: '#F4F1E8', soft: '#EFEBDF' },
        // 墨
        ink: { DEFAULT: '#16151A', soft: '#3A3841' },
        muted: '#6E6A61',
        faint: '#9C9689',
        // 规则线
        rule: { DEFAULT: '#D9D2C2', strong: '#16151A' },
        // 印泥红：强调 / 印章 / 错误
        seal: { DEFAULT: '#A8341C', soft: '#C4503A' },
        // 琥珀金：黑胶标签 / 播放进度
        gold: { DEFAULT: '#D8A94C', deep: '#B98A2E' },
        // 黑胶盘体
        vinyl: { DEFAULT: '#0E0E10', hi: '#3C3C43', mid: '#1C1C20' },
      },
      fontFamily: {
        serif: [
          '"Songti SC"',
          '"Source Han Serif SC"',
          '"Noto Serif SC"',
          '"Times New Roman"',
          'Georgia',
          'serif',
        ],
        sans: [
          '"Hiragino Sans GB"',
          '"PingFang SC"',
          '-apple-system',
          'BlinkMacSystemFont',
          '"Microsoft YaHei"',
          'sans-serif',
        ],
        num: ['"Avenir Next Condensed"', '"SF Mono"', 'Menlo', 'ui-monospace', 'sans-serif'],
      },
      letterSpacing: {
        kicker: '0.3em',
        wide2: '0.18em',
      },
      keyframes: {
        spinDisc: {
          '0%': { transform: 'rotate(0deg)' },
          '100%': { transform: 'rotate(360deg)' },
        },
        popIn: {
          '0%': { transform: 'scale(0.97) translateY(4px)', opacity: '0' },
          '100%': { transform: 'scale(1) translateY(0)', opacity: '1' },
        },
        fadeUp: {
          '0%': { transform: 'translateY(6px)', opacity: '0' },
          '100%': { transform: 'translateY(0)', opacity: '1' },
        },
        veil: {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        stamp: {
          '0%': { transform: 'scale(1.45) rotate(-8deg)', opacity: '0' },
          '60%': { transform: 'scale(1) rotate(-8deg)', opacity: '1' },
          '100%': { transform: 'scale(1) rotate(-8deg)', opacity: '1' },
        },
        nudge: {
          '0%, 100%': { transform: 'translateX(0)' },
          '25%': { transform: 'translateX(-4px)' },
          '55%': { transform: 'translateX(3px)' },
          '80%': { transform: 'translateX(-2px)' },
        },
      },
      animation: {
        'spin-disc': 'spinDisc 6s linear infinite',
        'pop-in': 'popIn 180ms cubic-bezier(0.2, 0, 0.2, 1)',
        'fade-up': 'fadeUp 260ms cubic-bezier(0.2, 0, 0.2, 1)',
        veil: 'veil 200ms ease-out',
        stamp: 'stamp 420ms cubic-bezier(0.2, 0.9, 0.3, 1) forwards',
        nudge: 'nudge 340ms ease-in-out',
      },
    },
  },
  plugins: [],
}
