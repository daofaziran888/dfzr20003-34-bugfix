import { request } from './client'
import { moduleMeta } from '@/data/modules'
import type { ActionResult, EntryRow, OverviewResult, PageResult } from '@/data/types'

export { moduleMeta }

export async function listEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<PageResult> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}?${query}`)
  if (!response.ok) throw new Error('业务数据读取失败')
  return await response.json()
}

export async function createEntry(
  key: string,
  values: Record<string, string>,
): Promise<ActionResult> {
  const response = await request(`/api/${key}`, {
    method: 'POST',
    body: JSON.stringify({ values }),
  })
  return await response.json()
}

export async function runAction(
  key: string,
  id: number,
  action: string,
): Promise<ActionResult> {
  const response = await request(`/api/${key}/${id}/actions`, {
    method: 'POST',
    body: JSON.stringify({ action }),
  })
  return await response.json()
}

export async function downloadEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<void> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}/export?${query}`)
  if (!response.ok) throw new Error('业务数据导出失败')
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `${key}.csv`
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}

export async function loadOverview(): Promise<OverviewResult> {
  const response = await request('/api/overview')
  if (!response.ok) throw new Error('运营概览读取失败')
  return await response.json()
}

export async function loadHeritageChain(
  params: Record<string, string>,
): Promise<any> {
  const query = new URLSearchParams(params).toString()
  const response = await request(`/api/cross/heritage-chain?${query}`)
  if (!response.ok) throw new Error('传承链读取失败')
  return await response.json()
}

export async function issueHeritageReceipt(
  params: Record<string, string>,
): Promise<any> {
  const query = new URLSearchParams(params).toString()
  const response = await request(`/api/cross/heritage-receipt?${query}`, { method: 'POST' })
  const payload = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(payload?.detail || '回执签发失败')
  return payload
}

export async function loadHeritageReceipt(receiptId: string): Promise<any> {
  const response = await request(`/api/cross/heritage-receipt/${encodeURIComponent(receiptId)}`)
  if (!response.ok) throw new Error('回执回查失败')
  return await response.json()
}

export async function verifyHeritageReceipt(receiptId: string): Promise<any> {
  const response = await request(
    `/api/cross/heritage-receipt/${encodeURIComponent(receiptId)}/verify`,
  )
  if (!response.ok) throw new Error('回执核对失败')
  return await response.json()
}

export async function bindAuthenticationWork(
  authenticationId: number,
  creationWorkId: number,
): Promise<ActionResult> {
  const query = new URLSearchParams({
    authentication_id: String(authenticationId),
    creation_work_id: String(creationWorkId),
  }).toString()
  const response = await request(`/api/cross/authentication/work?${query}`, { method: 'POST' })
  const payload = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(payload?.detail || '认证作品关联失败')
  return payload as ActionResult
}
