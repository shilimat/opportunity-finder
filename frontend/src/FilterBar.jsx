import { useState } from 'react'
import { CaretDownIcon, MagnifyingGlassIcon, SlidersHorizontalIcon, SortAscendingIcon, XIcon } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import {
  DropdownMenu, DropdownMenuCheckboxItem, DropdownMenuContent, DropdownMenuItem, DropdownMenuRadioGroup, DropdownMenuRadioItem,
  DropdownMenuSeparator, DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { InputGroup, InputGroupAddon, InputGroupInput } from '@/components/ui/input-group'
import { Toggle } from '@/components/ui/toggle'

const ITEM = 'py-2 pr-9 pl-2.5'
const flipped = (keys, key, single) => (keys.includes(key) ? keys.filter((k) => k !== key) : single ? [key] : [...keys, key])

function Menu({ filter, chosen, onChange }) {
  const { label, options, single } = filter
  const names = options.filter((o) => chosen.includes(o.key)).map((o) => o.label)
  const row = (o) => (
    <>
      <span className="min-w-0 flex-1 truncate">{o.label}</span>
      <span className="text-muted-foreground tabular-nums">{o.count}</span>
    </>
  )
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button type="button" variant="outline" className="filter" data-on={names.length > 0 || undefined}>
          {names.length === 0 ? label : names.length === 1 ? <><span className="sr-only">{label}: </span><span className="filter-value">{names[0]}</span></> : `${label}: ${names.length}`}
          <CaretDownIcon weight="bold" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent className="w-64 rounded-2xl p-1.5" sideOffset={6} collisionPadding={12}>
        {single ? (
          <DropdownMenuRadioGroup value={chosen[0] ?? ''} onValueChange={(key) => onChange(key ? [key] : [])}>
            <DropdownMenuRadioItem value="" className={ITEM}>{single}</DropdownMenuRadioItem>
            {options.map((o) => <DropdownMenuRadioItem key={o.key} value={o.key} className={ITEM}>{row(o)}</DropdownMenuRadioItem>)}
          </DropdownMenuRadioGroup>
        ) : options.map((o) => (
          <DropdownMenuCheckboxItem
            key={o.key} checked={chosen.includes(o.key)} className={ITEM}
            onSelect={(e) => e.preventDefault()} // stays open to pick several
            onCheckedChange={() => onChange(flipped(chosen, o.key))}
          >
            {row(o)}
          </DropdownMenuCheckboxItem>
        ))}
        {!single && names.length > 0 && (
          <>
            <DropdownMenuSeparator />
            <DropdownMenuItem className={ITEM} onSelect={() => onChange([])}>Clear</DropdownMenuItem>
          </>
        )}
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

/** Phones have no room for a row of menus, so every choice is on one panel. */
function Panel({ filters, picked, used, onFlip, onReset, done }) {
  const [open, setOpen] = useState(false)
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button type="button" variant="outline" className="filter" data-on={used > 0 || undefined}>
          <SlidersHorizontalIcon weight="bold" />Filters{used > 0 && `: ${used}`}
        </Button>
      </DialogTrigger>
      <DialogContent className="filter-panel" aria-describedby={undefined}>
        <DialogTitle className="filter-panel-title">Filters</DialogTitle>
        <div className="filter-panel-body">
          {filters.map((f) => (
            <div key={f.key} role="group" aria-label={f.label}>
              <h3>{f.label}</h3>
              <div className="filter-chips">
                {f.options.map((o) => {
                  const on = Boolean(picked[f.key]?.includes(o.key))
                  return (
                    <Toggle key={o.key} variant="outline" className="filter-chip" pressed={on} disabled={!on && o.count === 0} onPressedChange={() => onFlip(f, o.key)}>
                      {o.label}<span className="tabular-nums">{o.count}</span>
                    </Toggle>
                  )
                })}
              </div>
            </div>
          ))}
        </div>
        <div className="filter-panel-foot">
          <Button type="button" variant="ghost" size="lg" disabled={used === 0} onClick={onReset}>Clear</Button>
          <Button type="button" size="lg" className="flex-1" onClick={() => setOpen(false)}>{done}</Button>
        </div>
      </DialogContent>
    </Dialog>
  )
}

/** Search, order and filters. `filters` only holds choices that lead somewhere, each with its count. */
export default function FilterBar({ filters, picked, onPick, query, onQuery, sorts, sort, onSort, summary, done, onClear }) {
  const chosen = filters.flatMap((f) => f.options.filter((o) => picked[f.key]?.includes(o.key)).map((o) => ({ f, o })))
  const flip = (f, key) => onPick({ ...picked, [f.key]: flipped(picked[f.key] ?? [], key, f.single) })
  return (
    <section aria-label="Filters" className="filter-bar">
      <div className="filter-top">
        <InputGroup className="filter-search rounded-full bg-card">
          <InputGroupInput type="search" aria-label="Search" placeholder="Search by title, employer…" value={query} onChange={(e) => onQuery(e.target.value)} />
          <InputGroupAddon><MagnifyingGlassIcon weight="bold" /></InputGroupAddon>
        </InputGroup>
        {filters.length > 0 && (
          <div className="filter-phone">
            <Panel filters={filters} picked={picked} used={chosen.length} onFlip={flip} onReset={() => onPick({})} done={done} />
          </div>
        )}
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button type="button" variant="outline" className="filter" aria-label={`Sort by: ${sorts[sort]}`}>
              <SortAscendingIcon weight="bold" />{sorts[sort]}
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-52 rounded-2xl p-1.5" sideOffset={6} collisionPadding={12}>
            <DropdownMenuRadioGroup value={sort} onValueChange={onSort}>
              {Object.entries(sorts).map(([key, label]) => <DropdownMenuRadioItem key={key} value={key} className={ITEM}>{label}</DropdownMenuRadioItem>)}
            </DropdownMenuRadioGroup>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
      {filters.length > 0 && (
        <div className="filter-row">
          {filters.map((f) => (
            <Menu key={f.key} filter={f} chosen={picked[f.key] ?? []} onChange={(keys) => onPick({ ...picked, [f.key]: keys })} />
          ))}
        </div>
      )}
      {chosen.length > 0 && (
        <div role="group" aria-label="Filters in use" className="filter-phone filter-chips">
          {chosen.map(({ f, o }) => (
            <Button key={f.key + o.key} type="button" variant="outline" className="filter-used" aria-label={`Remove ${f.label}: ${o.label}`} onClick={() => flip(f, o.key)}>
              {o.key === 'unsaid' ? `${f.label}: ${o.label.toLowerCase()}` : o.label}<XIcon weight="bold" />
            </Button>
          ))}
        </div>
      )}
      <div className="filter-summary">
        <p role="status">{summary}</p>
        {onClear && <Button type="button" variant="ghost" size="sm" onClick={onClear}><XIcon weight="bold" />Clear filters</Button>}
      </div>
    </section>
  )
}
