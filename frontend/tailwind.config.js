/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        navy: {
          50:  '#e8edf5',
          100: '#c5d1e6',
          200: '#9fb3d4',
          300: '#7a94c1',
          400: '#5f7eb4',
          500: '#4568a7',
          600: '#3c5d9a',
          700: '#2f4f89',
          800: '#1B2A4A',
          900: '#0f1c35',
          950: '#080e1c',
        },
        agent: {
          blue:   '#4A9EFF',
          green:  '#4AFF91',
          orange: '#FF9F4A',
          red:    '#FF4A6E',
          yellow: '#FFE44A',
          purple: '#B44AFF',
        }
      },
      fontFamily: {
        mono: ['JetBrains Mono', 'Fira Code', 'Fira Mono', 'Courier New', 'monospace'],
      },
      animation: {
        'blink': 'blink 1s step-end infinite',
        'fade-in': 'fadeIn 0.3s ease-in-out',
        'slide-up': 'slideUp 0.4s ease-out',
        'pulse-slow': 'pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite',
      },
      keyframes: {
        blink: {
          '0%, 100%': { opacity: '1' },
          '50%': { opacity: '0' },
        },
        fadeIn: {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        slideUp: {
          '0%': { opacity: '0', transform: 'translateY(20px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        }
      }
    },
  },
  plugins: [],
}
