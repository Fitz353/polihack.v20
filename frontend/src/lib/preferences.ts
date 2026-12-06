// Choices the user makes in the top bar, remembered in this browser.
import i18n, { LANGUAGES } from '@/i18n'

export type Language = (typeof LANGUAGES)[number]

const THEME_KEY = 'notarly.theme'
const LANGUAGE_KEY = 'notarly.language' // also read in i18n.ts

export function setLanguage(language: Language) {
  localStorage.setItem(LANGUAGE_KEY, language)
  document.documentElement.lang = language
  void i18n.changeLanguage(language)
}

export function isDark(): boolean {
  return document.documentElement.classList.contains('dark')
}

export function setDark(dark: boolean) {
  localStorage.setItem(THEME_KEY, dark ? 'dark' : 'light')
  document.documentElement.classList.toggle('dark', dark)
}

export function applyStoredTheme() {
  document.documentElement.classList.toggle('dark', localStorage.getItem(THEME_KEY) === 'dark')
}
