// Set the theme before the first paint, so dark mode doesn't flash white.
var theme = localStorage.getItem('theme')
if (theme !== 'dark' && theme !== 'light') theme = matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
document.documentElement.classList.toggle('dark', theme === 'dark')
