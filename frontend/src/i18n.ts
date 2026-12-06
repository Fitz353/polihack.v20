// UI strings: English by default, Romanian through the toggle (docs/product.md section 5).
// Every UI string goes through t(); add each key to both locale files.
import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'

import en from '@/locales/en.json'
import ro from '@/locales/ro.json'

export const LANGUAGES = ['en', 'ro'] as const

// The language picked in the top bar (lib/preferences.ts), remembered in this browser.
const stored = typeof localStorage === 'undefined' ? null : localStorage.getItem('notarly.language')
const initial = LANGUAGES.find((language) => language === stored) ?? 'en'

void i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, ro: { translation: ro } },
  lng: initial,
  fallbackLng: 'en',
  interpolation: { escapeValue: false }, // React already escapes
})

// Screen readers and the browser read the page language from <html lang> (lib/preferences.ts sets it on toggle).
if (typeof document !== 'undefined') document.documentElement.lang = initial

export default i18n
