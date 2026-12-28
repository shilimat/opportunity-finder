import { useEffect, useRef, useState } from 'react'
import { CompassIcon, GearSixIcon, GlobeHemisphereWestIcon, MagnifyingGlassIcon, MoonIcon, SignOutIcon, SunIcon, TicketIcon, UserCircleIcon } from '@phosphor-icons/react'
import { Avatar, AvatarFallback } from '@/components/ui/avatar'
import { Button } from '@/components/ui/button'
import { Command, CommandDialog, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList } from '@/components/ui/command'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger } from '@/components/ui/dropdown-menu'
import { Brand, NavPill } from './controls'
import { Tile } from './Pass'

const NAV = [['', 'For you'], ['applications', 'My applications'], ['settings', 'Settings']]
const PLACES = [
  ['', 'For you', CompassIcon],
  ['applications', 'My applications', TicketIcon],
  ['settings/profile', 'Edit your profile', UserCircleIcon],
  ['settings/sites', 'Sites to search', GlobeHemisphereWestIcon],
]
/** Every typed word has to be there; cmdk's own matching accepts scattered letters. */
const hasWords = (text, search) =>
  search.toLowerCase().split(/\s+/).every((word) => text.toLowerCase().includes(word)) ? 1 : 0
const go = (path) => { window.location.hash = `#/${path}` }

function Finder({ matches }) {
  const [open, setOpen] = useState(false)
  const button = useRef(null)
  const picked = useRef(false)
  useEffect(() => {
    const onKey = (e) => {
      if (e.key.toLowerCase() !== 'k' || !(e.ctrlKey || e.metaKey)) return
      e.preventDefault()
      setOpen((was) => !was)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const pick = (path) => { picked.current = true; setOpen(false); go(path) }
  function onClosed(e) {
    // Closed without picking: back to the button. Otherwise the new page decides.
    if (!picked.current) {
      e.preventDefault()
      button.current.focus()
    }
    picked.current = false
  }
  const listed = matches.filter((m) => !m.excluded && m.fit !== 'weak' && m.opportunity.stage !== 'dismissed')
  return (
    <>
      <Button ref={button} type="button" variant="outline" className="text-muted-foreground max-lg:size-9 max-lg:px-0 lg:w-52 lg:justify-start" onClick={() => setOpen(true)}>
        <MagnifyingGlassIcon weight="bold" />
        <span className="max-lg:sr-only">Find anything</span>
        <kbd aria-hidden="true" className="ml-auto font-sans text-xs max-lg:hidden">Ctrl K</kbd>
      </Button>
      <CommandDialog open={open} onOpenChange={setOpen} onCloseAutoFocus={onClosed} title="Find anything" description="Search your matches and pages" className="sm:max-w-lg">
        <Command filter={hasWords}>
          <CommandInput placeholder="Search matches and pages" />
          <CommandList>
            <CommandEmpty>Nothing found.</CommandEmpty>
            <CommandGroup heading="Pages">
              {PLACES.map(([path, text, Icon]) => <CommandItem key={path} onSelect={() => pick(path)}><Icon />{text}</CommandItem>)}
            </CommandGroup>
            <CommandGroup heading="Opportunities">
              {listed.map(({ opportunity: o }) => (
                <CommandItem key={o.id} value={`${o.title} ${o.organization} ${o.id}`} onSelect={() => pick(`opportunity/${o.id}`)}>
                  <Tile opportunity={o} className="small" />
                  <span className="min-w-0"><span className="block truncate">{o.title}</span><span className="block truncate text-xs text-muted-foreground">{o.organization}</span></span>
                </CommandItem>
              ))}
            </CommandGroup>
          </CommandList>
        </Command>
      </CommandDialog>
    </>
  )
}

export default function Header({ page, matches, user, ready, theme, onTheme, onSignOut }) {
  const dark = theme === 'dark'
  return (
    <header className="top">
      <div>
        <Brand />
        {ready && (
          <nav aria-label="Main">
            {NAV.map(([key, text]) => <NavPill key={key} href={`#/${key}`} current={page === key}>{text}</NavPill>)}
          </nav>
        )}
        <div className="top-actions">
          {ready && <Finder matches={matches} />}
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button type="button" variant="ghost" size="icon" aria-label="Your account">
                <Avatar><AvatarFallback className="bg-primary font-medium text-primary-foreground">{user.email[0].toUpperCase()}</AvatarFallback></Avatar>
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-60">
              <DropdownMenuLabel className="truncate">{user.email}</DropdownMenuLabel>
              <DropdownMenuSeparator />
              {ready && <DropdownMenuItem onSelect={() => go('settings/account')}><GearSixIcon />Account</DropdownMenuItem>}
              <DropdownMenuItem onSelect={onTheme}>{dark ? <SunIcon /> : <MoonIcon />}{dark ? 'Light theme' : 'Dark theme'}</DropdownMenuItem>
              <DropdownMenuSeparator />
              <DropdownMenuItem onSelect={onSignOut}><SignOutIcon />Sign out</DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </div>
    </header>
  )
}
