// The client's chats with Paperclip, as this browser remembers them: only ids and start times (the conversations
// themselves live in agent 2). null is the main chat, where the office's messages arrive; it can't be closed.
export type PaperclipChat = { id: string; started: string }

const listKey = (userId: number) => `notarly.paperclipChats.${userId}`
const currentKey = (userId: number) => `notarly.paperclipChat.${userId}`

export function loadChats(userId: number): PaperclipChat[] {
  try {
    const parsed: unknown = JSON.parse(localStorage.getItem(listKey(userId)) ?? '[]')
    return Array.isArray(parsed) ? (parsed as PaperclipChat[]).filter((c) => typeof c?.id === 'string') : []
  } catch {
    return [] // a damaged list only loses the menu entries, never a conversation
  }
}

export function saveChats(userId: number, chats: PaperclipChat[]) {
  localStorage.setItem(listKey(userId), JSON.stringify(chats))
}

export function loadCurrent(userId: number): string | null {
  const id = localStorage.getItem(currentKey(userId))
  return id && loadChats(userId).some((c) => c.id === id) ? id : null
}

export function saveCurrent(userId: number, id: string | null) {
  if (id) localStorage.setItem(currentKey(userId), id)
  else localStorage.removeItem(currentKey(userId))
}
