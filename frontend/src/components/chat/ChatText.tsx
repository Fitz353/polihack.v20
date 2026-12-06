import type { ReactNode } from 'react'

// The bit of Markdown the models write (bold, italics, inline code, headings, bullet and numbered lists), shown as
// formatted text instead of raw stars and hashes. Built from React elements, never as HTML, so a reply can't inject
// markup.
const INLINE = /(\*\*[^*]+\*\*|__[^_]+__|`[^`]+`|\*[^*\s][^*]*\*)/g

function inline(text: string): ReactNode[] {
  return text.split(INLINE).map((piece, index) => {
    if (/^(\*\*|__).+\1$/.test(piece)) return <strong key={index}>{piece.slice(2, -2)}</strong>
    if (/^`.+`$/.test(piece)) return <code key={index} className="rounded bg-black/20 px-1 font-mono text-[0.85em]">{piece.slice(1, -1)}</code>
    if (/^\*.+\*$/.test(piece)) return <em key={index}>{piece.slice(1, -1)}</em>
    return piece
  })
}

type Block = { kind: 'p' | 'h'; text: string } | { kind: 'ul' | 'ol'; items: string[] }

function blocks(text: string): Block[] {
  const found: Block[] = []
  for (const line of text.split('\n')) {
    const bullet = line.match(/^\s*[-*•]\s+(.*)$/)
    const numbered = line.match(/^\s*\d+[.)]\s+(.*)$/)
    const heading = line.match(/^\s*#{1,6}\s+(.*)$/)
    const last = found.at(-1)
    if (bullet || numbered) {
      const kind = bullet ? 'ul' : 'ol'
      const item = (bullet ?? numbered)![1]
      if (last && last.kind === kind) last.items.push(item)
      else found.push({ kind, items: [item] })
    } else if (heading) {
      found.push({ kind: 'h', text: heading[1] })
    } else if (line.trim()) {
      if (last?.kind === 'p') last.text += `\n${line}`
      else found.push({ kind: 'p', text: line })
    } else {
      found.push({ kind: 'p', text: '' }) // a blank line ends the paragraph
    }
  }
  return found.filter((block) => block.kind !== 'p' || block.text)
}

export default function ChatText({ text }: { text: string }) {
  return (
    <div className="flex flex-col gap-1.5">
      {blocks(text).map((block, index) => {
        switch (block.kind) {
          case 'h':
            return <p key={index} className="font-semibold">{inline(block.text)}</p>
          case 'ul':
          case 'ol': {
            const List = block.kind
            return (
              <List key={index} className={`flex flex-col gap-0.5 pl-5 ${block.kind === 'ul' ? 'list-disc' : 'list-decimal'}`}>
                {block.items.map((item, i) => (
                  <li key={i}>{inline(item)}</li>
                ))}
              </List>
            )
          }
          default:
            return <p key={index} className="whitespace-pre-wrap">{inline(block.text)}</p>
        }
      })}
    </div>
  )
}
