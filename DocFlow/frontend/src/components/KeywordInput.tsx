import { useState, type ClipboardEvent, type KeyboardEvent } from 'react'
import { X } from 'lucide-react'

interface Props {
  value: string[]
  onChange: (value: string[]) => void
}

/** Editor de tags: Enter ou vírgula adiciona; colar uma lista (uma por linha ou separada por vírgula/;) adiciona todas. */
export function KeywordInput({ value, onChange }: Props) {
  const [draft, setDraft] = useState('')

  function add(raw: string) {
    const known = new Set(value.map((k) => k.toUpperCase()))
    const incoming = raw
      .split(/[\n,;]+/)
      .map((k) => k.trim())
      .filter((k) => k && !known.has(k.toUpperCase()))
    const unique = Array.from(new Map(incoming.map((k) => [k.toUpperCase(), k])).values())
    if (unique.length) onChange([...value, ...unique])
    setDraft('')
  }

  function onKeyDown(e: KeyboardEvent<HTMLInputElement>) {
    if (e.key === 'Enter' || e.key === ',') {
      e.preventDefault()
      add(draft)
    } else if (e.key === 'Backspace' && !draft && value.length) {
      onChange(value.slice(0, -1))
    }
  }

  function onPaste(e: ClipboardEvent<HTMLInputElement>) {
    const text = e.clipboardData.getData('text')
    if (/[\n,;]/.test(text)) {
      e.preventDefault()
      add(text)
    }
  }

  return (
    <div>
      <div style={{ marginBottom: 6 }}>
        {value.map((k) => (
          <span className="kw" key={k}>
            {k}
            <button type="button" onClick={() => onChange(value.filter((x) => x !== k))} aria-label={`Remover ${k}`}>
              <X size={12} />
            </button>
          </span>
        ))}
      </div>
      <input
        type="text"
        value={draft}
        placeholder="Digite uma palavra ou frase e pressione Enter"
        onChange={(e) => setDraft(e.target.value)}
        onKeyDown={onKeyDown}
        onPaste={onPaste}
        onBlur={() => draft.trim() && add(draft)}
      />
    </div>
  )
}
