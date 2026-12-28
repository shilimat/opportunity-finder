import { useEffect, useId, useRef, useState } from 'react'
import { CaretDownIcon, CheckCircleIcon, CheckIcon, EyeIcon, EyeSlashIcon, PlusIcon, XIcon } from '@phosphor-icons/react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Toggle } from '@/components/ui/toggle'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { cn } from '@/lib/utils'

const same = (a, b) => a.toLowerCase() === b.toLowerCase()

const PICKED =
  'aria-pressed:border-brand aria-pressed:bg-picked aria-pressed:text-ink data-[state=on]:bg-picked'

/** Pick exactly one. */
export function Segmented({ label, options, value, onChange }) {
  return (
    <ToggleGroup
      type="single"
      spacing={1}
      aria-label={label}
      value={value ?? ''}
      // Pressing the chosen option again would clear it.
      onValueChange={(next) => next && onChange(next)}
      className="max-w-full flex-wrap rounded-[1.375rem] bg-muted p-1"
    >
      {Object.entries(options).map(([key, text]) => (
        <ToggleGroupItem
          key={key}
          value={key}
          className="rounded-full px-3.5 text-muted-foreground hover:bg-transparent data-[state=on]:bg-card data-[state=on]:text-ink data-[state=on]:shadow-sm max-sm:px-2.5 dark:data-[state=on]:bg-primary/20"
        >
          {text}
        </ToggleGroupItem>
      ))}
    </ToggleGroup>
  )
}

/** A dropdown for picking exactly one. */
export function Picker({ label, options, value, onChange }) {
  return (
    <Select value={value} onValueChange={onChange}>
      <SelectTrigger aria-label={label}>
        <SelectValue />
      </SelectTrigger>
      <SelectContent position="popper" align="end">
        <SelectGroup>
          {Object.entries(options).map(([key, text]) => <SelectItem key={key} value={key}>{text}</SelectItem>)}
        </SelectGroup>
      </SelectContent>
    </Select>
  )
}

/** Pick any number. */
export function Choice({ on, onClick, children }) {
  return (
    <Toggle
      variant="outline"
      pressed={on}
      onPressedChange={onClick}
      className={cn('h-9 gap-1.5 rounded-full bg-card pr-3.5 pl-3 text-muted-foreground', PICKED)}
    >
      {on ? <CheckIcon weight="bold" /> : <PlusIcon weight="bold" />}
      {children}
    </Toggle>
  )
}

/** Pick any number, with room for an icon and a description. */
export function ChoiceCard({ on, onClick, children }) {
  return (
    <Toggle variant="outline" pressed={on} onPressedChange={onClick} className={cn('choice-card lift grid h-auto content-start items-start justify-start justify-items-start gap-px bg-card p-4 text-left font-normal whitespace-normal [&>span:not(.glyph)]:text-[13px] [&>span:not(.glyph)]:text-muted-foreground', PICKED)}>
      {children}
      {on && <CheckCircleIcon weight="fill" className="quick-on" />}
    </Toggle>
  )
}

export function Removable({ children, name, onRemove }) {
  return (
    <Badge variant="outline" className="h-9 gap-1 border-brand bg-picked pr-1 pl-3.5 text-sm text-ink">
      {children}
      <Button type="button" variant="ghost" size="icon-sm" className="hover:bg-primary/10 hover:text-ink" aria-label={`Remove ${name}`} onClick={onRemove}>
        <XIcon weight="bold" />
      </Button>
    </Badge>
  )
}

/** A link in a menu. */
export function NavPill({ href, current, children }) {
  return (
    <Button asChild variant="ghost" className={current ? 'bg-accent hover:bg-accent' : 'text-muted-foreground'}>
      <a href={href} aria-current={current ? 'page' : undefined}>{children}</a>
    </Button>
  )
}

export function Brand() {
  return (
    <span className="brand">
      {/* Two eyes looking for something. The same drawing is in public/favicon.svg. */}
      <svg className="brand-mark" viewBox="0 0 30 15" aria-hidden="true">
        <circle cx="7.5" cy="7.5" r="7.5" />
        <circle cx="22.5" cy="7.5" r="7.5" />
        <g><circle cx="9.9" cy="4.9" r="3" /><circle cx="24.9" cy="4.9" r="3" /></g>
      </svg>
      Opportunity Finder
    </span>
  )
}

/** Text box with suggestions. With onlyListed, it opens the whole list. Otherwise anything typed can be added. */
export function AddBox({ label, placeholder, options = [], taken, onAdd, onlyListed = false }) {
  const [text, setText] = useState('')
  const start = onlyListed ? -1 : 0 // nothing is chosen in the whole list, so Enter can't pick by accident
  const [active, setActive] = useState(start)
  const [open, setOpen] = useState(false)
  const id = useId()
  const input = useRef(null)
  const listbox = useRef(null)

  const typed = text.trim()
  const free = options.filter((o) => !taken.some((t) => same(t, o)))
  const found = typed
    ? free
        .filter((o) => o.toLowerCase().includes(typed.toLowerCase()))
        .sort((a, b) => a.toLowerCase().indexOf(typed.toLowerCase()) - b.toLowerCase().indexOf(typed.toLowerCase()))
        .slice(0, 6)
    : onlyListed ? free : []
  const isNew = !onlyListed && typed && ![...found, ...taken].some((o) => same(o, typed))
  const choices = isNew ? [...found, typed] : found
  const showing = open && choices.length > 0

  useEffect(() => {
    if (showing && active >= 0) listbox.current.children[active]?.scrollIntoView({ block: 'nearest' })
  }, [showing, active])
  useEffect(() => {
    // A long list would otherwise open below the edge of a small screen.
    if (showing && onlyListed) listbox.current.scrollIntoView({ block: 'nearest' })
  }, [showing, onlyListed])

  function add(value) {
    if (value && !taken.some((t) => same(t, value))) onAdd(value.slice(0, 80))
    setText('')
    setActive(start)
    input.current.focus()
  }

  function onKeyDown(e) {
    if (e.nativeEvent.isComposing) return
    if (e.key === 'Enter' || (e.key === ',' && typed)) {
      e.preventDefault()
      add(choices[active])
    } else if (showing && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) {
      e.preventDefault()
      const step = e.key === 'ArrowDown' ? 1 : -1
      setActive(active < 0 && step < 0 ? choices.length - 1 : (active + step + choices.length) % choices.length)
    } else if (e.key === 'Escape') {
      setOpen(false)
    }
  }

  return (
    <div className="add-box">
      {onlyListed ? <CaretDownIcon size={16} weight="bold" aria-hidden="true" /> : <PlusIcon size={16} weight="bold" aria-hidden="true" />}
      <Input
        ref={input}
        className="pl-9"
        role="combobox"
        aria-label={label}
        aria-expanded={showing}
        aria-controls={id}
        aria-autocomplete="list"
        aria-activedescendant={showing && active >= 0 ? `${id}-${active}` : undefined}
        placeholder={placeholder}
        autoComplete="off"
        value={text}
        onKeyDown={onKeyDown}
        onFocus={() => setOpen(true)}
        onClick={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onChange={(e) => {
          setText(e.target.value)
          setActive(e.target.value.trim() ? 0 : start)
          setOpen(true)
        }}
      />
      {showing && (
        // Keep focus in the box, so the list isn't closed before a click or scroll lands.
        <ul ref={listbox} id={id} role="listbox" aria-label={label} onMouseDown={(e) => e.preventDefault()}>
          {choices.map((choice, i) => (
            <li
              key={choice}
              id={`${id}-${i}`}
              role="option"
              aria-selected={i === active}
              // Not when the list merely scrolls under a mouse at rest: Enter would then pick that one.
              onMouseMove={(e) => (e.movementX || e.movementY) && setActive(i)}
              onClick={() => add(choice)}
            >
              {isNew && i === choices.length - 1 ? `Add “${choice}”` : choice}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

/** Lets people check what they typed. */
export function PasswordField({ label, hint, ...props }) {
  const [shown, setShown] = useState(false)
  const id = useId()
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <div className="relative">
        <Input {...props} id={id} className="pr-10" type={shown ? 'text' : 'password'} aria-describedby={hint ? `${id}-hint` : undefined} />
        <button type="button" className="show-password" aria-label={shown ? 'Hide password' : 'Show password'} onClick={() => setShown(!shown)}>
          {shown ? <EyeSlashIcon size={20} aria-hidden="true" /> : <EyeIcon size={20} aria-hidden="true" />}
        </button>
      </div>
      {hint && <span id={`${id}-hint`} className="muted small">{hint}</span>}
    </div>
  )
}

/** A name that shows when you point at an icon button. */
export function Hint({ text, children }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>{children}</TooltipTrigger>
      <TooltipContent>{text}</TooltipContent>
    </Tooltip>
  )
}
