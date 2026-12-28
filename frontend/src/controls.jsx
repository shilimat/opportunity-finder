import { useId, useRef, useState } from 'react'
import { CheckCircleIcon, CheckIcon, CompassIcon, PlusIcon, XIcon } from '@phosphor-icons/react'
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
      <span className="brand-mark"><CompassIcon weight="fill" aria-hidden="true" /></span>
      Opportunity Finder
    </span>
  )
}

/** Text box with suggestions. Unless onlyListed is set, anything typed can be added. */
export function AddBox({ label, placeholder, options = [], taken, onAdd, onlyListed = false }) {
  const [text, setText] = useState('')
  const [active, setActive] = useState(0)
  const [open, setOpen] = useState(false)
  const id = useId()
  const input = useRef(null)

  const typed = text.trim()
  const free = options.filter((o) => !taken.some((t) => same(t, o)))
  const found = typed
    ? free
        .filter((o) => o.toLowerCase().includes(typed.toLowerCase()))
        .sort((a, b) => a.toLowerCase().indexOf(typed.toLowerCase()) - b.toLowerCase().indexOf(typed.toLowerCase()))
        .slice(0, 6)
    : []
  const isNew = !onlyListed && typed && ![...found, ...taken].some((o) => same(o, typed))
  const choices = isNew ? [...found, typed] : found
  const showing = open && choices.length > 0

  function add(value) {
    if (value && !taken.some((t) => same(t, value))) onAdd(value.slice(0, 80))
    setText('')
    setActive(0)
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
      setActive((active + step + choices.length) % choices.length)
    } else if (e.key === 'Escape') {
      setOpen(false)
    }
  }

  return (
    <div className="add-box">
      <PlusIcon size={16} weight="bold" aria-hidden="true" />
      <Input
        ref={input}
        className="pl-9"
        role="combobox"
        aria-label={label}
        aria-expanded={showing}
        aria-controls={id}
        aria-autocomplete="list"
        aria-activedescendant={showing ? `${id}-${active}` : undefined}
        placeholder={placeholder}
        autoComplete="off"
        value={text}
        onKeyDown={onKeyDown}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onChange={(e) => {
          setText(e.target.value)
          setActive(0)
          setOpen(true)
        }}
      />
      {showing && (
        <ul id={id} role="listbox" aria-label={label}>
          {choices.map((choice, i) => (
            <li
              key={choice}
              id={`${id}-${i}`}
              role="option"
              aria-selected={i === active}
              // Keep focus in the box, so the list isn't closed before the click lands.
              onMouseDown={(e) => e.preventDefault()}
              onMouseEnter={() => setActive(i)}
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

/** A name that shows when you point at an icon button. */
export function Hint({ text, children }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>{children}</TooltipTrigger>
      <TooltipContent>{text}</TooltipContent>
    </Tooltip>
  )
}
