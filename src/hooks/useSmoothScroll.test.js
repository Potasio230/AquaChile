import { act, fireEvent, renderHook } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import useSmoothScroll from './useSmoothScroll'

function setupTarget({ top = 300, headerHeight = 50 } = {}) {
  const header = document.createElement('header')
  header.className = 'site-header'
  Object.defineProperty(header, 'offsetHeight', { value: headerHeight })
  const target = document.createElement('section')
  target.id = 'proceso'
  target.getBoundingClientRect = () => ({ top })
  const link = document.createElement('a')
  link.href = '#proceso'
  document.body.append(header, target, link)
  return { link }
}

function setReducedMotion(matches) {
  Object.defineProperty(window, 'matchMedia', {
    configurable: true,
    value: vi.fn().mockReturnValue({ matches }),
  })
}

describe('useSmoothScroll', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    window.history.replaceState(null, '', '/')
  })

  it('hace scroll inmediato cuando el sistema solicita movimiento reducido', () => {
    setReducedMotion(true)
    Object.defineProperty(window, 'scrollY', { configurable: true, value: 100 })
    const { link } = setupTarget()
    renderHook(() => useSmoothScroll())
    const event = new MouseEvent('click', { bubbles: true, cancelable: true })
    link.dispatchEvent(event)

    expect(event.defaultPrevented).toBe(true)
    expect(window.scrollTo).toHaveBeenCalledWith({ top: 350, behavior: 'instant' })
    expect(window.location.hash).toBe('#proceso')
  })

  it('ignora enlaces modificados, selectores inválidos y destinos inexistentes', () => {
    setReducedMotion(true)
    renderHook(() => useSmoothScroll())
    const modified = document.createElement('a')
    modified.href = '#proceso'
    document.body.append(modified)
    const ctrlClick = new MouseEvent('click', { bubbles: true, cancelable: true, ctrlKey: true })
    modified.dispatchEvent(ctrlClick)
    expect(ctrlClick.defaultPrevented).toBe(false)

    const invalid = document.createElement('a')
    invalid.setAttribute('href', '#[')
    document.body.append(invalid)
    invalid.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }))

    const missing = document.createElement('a')
    missing.href = '#no-existe'
    document.body.append(missing)
    missing.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }))
    expect(window.scrollTo).not.toHaveBeenCalled()
  })

  it('anima el desplazamiento y se detiene ante una interrupción del usuario', () => {
    setReducedMotion(false)
    window.__scrollConfig.duration = 999_999
    Object.defineProperty(window, 'scrollY', { configurable: true, value: 0 })
    const { link } = setupTarget({ top: 500, headerHeight: 0 })
    const frames = []
    vi.spyOn(window, 'requestAnimationFrame').mockImplementation((callback) => {
      frames.push(callback)
      return 17
    })
    const cancel = vi.spyOn(window, 'cancelAnimationFrame').mockImplementation(() => {})
    vi.spyOn(performance, 'now').mockReturnValue(1_000)
    renderHook(() => useSmoothScroll())

    fireEvent.click(link)
    expect(frames).toHaveLength(1)
    act(() => frames[0](2_500))
    expect(window.scrollTo).toHaveBeenCalledWith(expect.objectContaining({ behavior: 'instant' }))
    expect(frames).toHaveLength(2)
    fireEvent.wheel(window)
    expect(cancel).toHaveBeenCalledWith(17)
  })
})
