export function scrollNearest(element: Element | null) {
  element?.scrollIntoView({ block: 'nearest', inline: 'nearest' })
}

export function revealOnKeyboardFocus(target: Element, box: Element = target) {
  if (target.matches(':focus-visible')) {
    scrollNearest(box)
  }
}
