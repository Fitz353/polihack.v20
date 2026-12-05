// UI strings: English by default, Romanian through the toggle (docs/product.md section 5).
// Every UI string goes through t(); add each key to both locale files.
import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'

import en from '@/locales/en.json'
import ro from '@/locales/ro.json'

export const LANGUAGES = ['en', 'ro'] as const

void i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, ro: { translation: ro } },
  lng: 'en',
  fallbackLng: 'en',
  interpolation: { escapeValue: false }, // React already escapes
})

export default i18n
