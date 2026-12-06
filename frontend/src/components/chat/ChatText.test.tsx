import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import ChatText from '@/components/chat/ChatText'

describe('chat text', () => {
  it('shows the Markdown models write as formatting, without the marks', () => {
    const { container } = render(
      <ChatText text={'### Needed first\n* **Property title** proves *ownership*\n* `ID card`\n\n1. Upload\n2. Book'} />,
    )
    expect(screen.getByText('Needed first')).toHaveClass('font-semibold')
    expect(screen.getByText('Property title').tagName).toBe('STRONG')
    expect(screen.getByText('ownership').tagName).toBe('EM')
    expect(screen.getByText('ID card').tagName).toBe('CODE')
    expect(container.querySelectorAll('ul > li')).toHaveLength(2)
    expect(container.querySelectorAll('ol > li')).toHaveLength(2)
    expect(container.textContent).not.toMatch(/[*#`]/)
  })

  it('never turns a reply into markup', () => {
    const { container } = render(<ChatText text={'<img src=x onerror=alert(1)> **hi**'} />)
    expect(container.querySelector('img')).toBeNull()
    expect(container.textContent).toContain('<img src=x onerror=alert(1)>')
  })
})
