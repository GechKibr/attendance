export function formatTime(value) {
  return new Date(value).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

export function initials(name = '') {
  return name.split(' ').map((part) => part[0]).slice(0, 2).join('')
}
