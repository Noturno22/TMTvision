import { useEffect } from 'react'
import { useLive } from './live'
import { ageLabel } from './format'
import type { StatusPayload } from './types'

export function sourceLabel(status: StatusPayload | null): string {
  const id = status?.source
  if (!id) return '—'
  const found = status?.sources?.find((s) => s.id === id)
  return found?.label ?? id
}

export function offlineNotice(status: StatusPayload | null): string {
  return `EA offline — anexe o Quan5 ao gráfico ou inicie o teste (fonte atual: ${sourceLabel(status)})`
}

export function offlineAckMsg(status: StatusPayload | null): string {
  return `EA offline (fonte: ${sourceLabel(status)}, status ${ageLabel(status?.ageSec)})`
}

export interface PendingAck {
  commandId: string
  revision: number
  edits: number
}

/**
 * Late-ack: o comando pode ficar órfão no control file e ser aplicado quando o
 * EA voltar (próximo teste/gráfico). Quando `lastCommandId` ecoar o commandId
 * enviado, dispara `onAck(revision, cleared)`.
 * `cleared=true` só se o usuário não editou nada depois do envio.
 */
export function useLateAck(
  pending: PendingAck | null,
  edits: number,
  onAck: (revision: number, cleared: boolean) => void,
): void {
  const { status } = useLive()
  const last = status?.ea?.lastCommandId
  useEffect(() => {
    if (!pending || !last || last !== pending.commandId) return
    onAck(pending.revision, pending.edits === edits)
  }, [pending, last, edits, onAck])
}
