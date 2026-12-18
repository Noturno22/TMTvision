import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { apiGet } from './api'
import type { LiveEvent, StatusPayload } from './types'

interface LiveValue {
  status: StatusPayload | null
  events: LiveEvent[]
  connected: boolean
  refresh: () => void
}

const LiveContext = createContext<LiveValue>({
  status: null,
  events: [],
  connected: false,
  refresh: () => {},
})

const MAX_EVENTS = 500

export function LiveProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<StatusPayload | null>(null)
  const [events, setEvents] = useState<LiveEvent[]>([])
  const [connected, setConnected] = useState(false)
  const retryRef = useRef(0)
  const timerRef = useRef<number | null>(null)

  const refresh = useCallback(() => {
    apiGet<StatusPayload>('/api/status')
      .then(setStatus)
      .catch(() => { /* keep last status to avoid flicker */ })
  }, [])

  useEffect(() => {
    refresh()
    let ws: WebSocket | null = null
    let closed = false

    const connect = () => {
      const proto = window.location.protocol === 'https:' ? 'wss' : 'ws'
      ws = new WebSocket(`${proto}://${window.location.host}/ws`)

      ws.onopen = () => {
        retryRef.current = 0
        setConnected(true)
      }

      ws.onmessage = (msg) => {
        let frame: { type?: string; data?: unknown }
        try {
          frame = JSON.parse(msg.data as string)
        } catch {
          return
        }
        if (frame.type === 'status') {
          setStatus(frame.data as StatusPayload)
        } else if (frame.type === 'event') {
          setEvents((prev) => [...prev, frame.data as LiveEvent].slice(-MAX_EVENTS))
        }
      }

      const scheduleRetry = () => {
        setConnected(false)
        if (closed) return
        const delay = Math.min(1000 * 2 ** retryRef.current, 15000)
        retryRef.current += 1
        timerRef.current = window.setTimeout(connect, delay)
      }

      ws.onclose = scheduleRetry
      ws.onerror = () => ws?.close()
    }

    connect()

    return () => {
      closed = true
      if (timerRef.current !== null) window.clearTimeout(timerRef.current)
      ws?.close()
    }
  }, [refresh])

  return (
    <LiveContext.Provider value={{ status, events, connected, refresh }}>
      {children}
    </LiveContext.Provider>
  )
}

export function useLive(): LiveValue {
  return useContext(LiveContext)
}
