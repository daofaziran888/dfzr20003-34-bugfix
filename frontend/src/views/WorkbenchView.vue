<template>
  <section class="page" :data-module="meta.key">
    <header class="page-head">
      <div>
        <h2>{{ meta.name }}</h2>
        <p class="page-desc">{{ meta.desc }}</p>
      </div>
      <div class="page-actions">
        <button class="btn primary" data-testid="open-create" type="button" @click="openCreate">
          登记{{ meta.entity }}
        </button>
        <button class="btn" data-testid="export" type="button" @click="exportRows">
          导出{{ meta.name }}清单
        </button>
        <button v-if="showHeritageChainButton" class="btn accent" data-testid="heritage-chain" type="button" @click="loadHeritageChain()">
          传承链追溯
        </button>
      </div>
    </header>

    <div class="stat-row">
      <article v-for="item in stats" :key="item.label" class="stat-card">
        <span class="stat-label">{{ item.label }}</span>
        <strong class="stat-value">{{ item.value }}</strong>
      </article>
    </div>

    <p class="status-legend">
      <span v-for="item in statusSummary" :key="item.status" class="legend-item">
        {{ item.status }}：{{ item.count }}
      </span>
    </p>

    <form class="filter-bar" @submit.prevent="reload">
      <label v-for="field in filterFields" :key="field" class="filter-item">
        <span>{{ field }}</span>
        <input v-model="filters[field]" :data-testid="`filter-${field}`" :placeholder="`按${field}检索`" />
      </label>
      <button class="btn" data-testid="query" type="submit">查询</button>
      <button class="btn ghost" data-testid="reset" type="button" @click="resetFilters">重置条件</button>
    </form>

    <table class="data-table">
      <thead>
        <tr>
          <th v-for="column in meta.fields" :key="column">{{ column }}</th>
          <th>当前状态</th>
          <th>可执行动作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="String(row.id)" :data-testid="`row-${row.id}`" :data-status="String(row.status)">
          <td v-for="column in meta.fields" :key="column">{{ row[column] ?? '—' }}</td>
          <td>{{ row.status }}</td>
          <td class="row-actions">
            <button
              v-for="action in meta.actions"
              :key="action"
              class="link"
              type="button"
              :data-testid="`action-${row.id}-${action}`"
              @click="runAction(action, row)"
            >
              {{ action }}
            </button>
            <button
              v-if="showHeritageChainButton"
              class="link"
              type="button"
              :data-testid="`trace-${row.id}`"
              @click="loadHeritageChain(row)"
            >
              追溯
            </button>
            <button
              v-if="meta.key === 'authentication'"
              class="link"
              type="button"
              :data-testid="`bind-${row.id}`"
              @click="openRelation(row)"
            >
              关联/改绑作品
            </button>
          </td>
        </tr>
        <tr v-if="!rows.length">
          <td :colspan="meta.fields.length + 2" class="empty-state">
            暂无{{ meta.name }}数据，可先登记{{ meta.entity }}
          </td>
        </tr>
      </tbody>
    </table>

    <div v-if="showCreate" class="modal-backdrop" data-testid="create-modal">
      <form class="modal" @submit.prevent="submitCreate">
        <h3>登记{{ meta.entity }}</h3>
        <label v-for="field in meta.fields" :key="field" class="create-field">
          <span>{{ field }}</span>
          <input v-model="createValues[field]" :data-testid="`create-${field}`" required />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="showCreate = false">取消</button>
          <button class="btn primary" data-testid="submit-create" type="submit" :disabled="creating">
            {{ creating ? '提交中…' : '确认登记' }}
          </button>
        </div>
      </form>
    </div>

    <div v-if="relationTarget" class="modal-backdrop" data-testid="relation-modal">
      <form class="modal" @submit.prevent="submitRelation">
        <h3>作品认证关联作品</h3>
        <p class="page-desc">
          认证「{{ relationTarget['认证类型'] }}」当前关联作品号
          {{ relationTarget['作品ID'] ?? '—' }}（{{ relationTarget['作品名称'] || '—' }}）。
          改绑只按作品号，不按作品名称，同名作品不会被串到对方链上。
        </p>
        <label class="create-field">
          <span>目标作品号</span>
          <input v-model="relationWorkId" data-testid="relation-work-id" placeholder="输入作品主键" required />
        </label>
        <p v-if="relationError" class="error-text">{{ relationError }}</p>
        <div class="page-actions">
          <button class="btn" type="button" @click="relationTarget = null">取消</button>
          <button class="btn primary" data-testid="submit-relation" type="submit" :disabled="relating">
            {{ relating ? '提交中…' : '确认改绑' }}
          </button>
        </div>
      </form>
    </div>

    <footer class="page-foot">
      <span>共 {{ total }} 条{{ meta.name }}记录</span>
      <span v-if="errorMessage" class="error-text">{{ errorMessage }}</span>
      <span v-if="crossRefInfo" class="cross-ref-info">{{ crossRefInfo }}</span>
    </footer>

    <!-- 跨模块传承链面板 -->
    <aside v-if="showHeritagePanel" class="heritage-panel" data-testid="heritage-panel">
      <div class="panel-head">
        <h3>技艺传承链</h3>
        <div class="panel-head-tools">
          <label class="receipt-field">
            <span>{{ meta.key === 'skill_card' ? '联合追溯传承人号' : '联合追溯技艺号' }}</span>
            <input v-model="pairedOriginId" data-testid="paired-origin" placeholder="可选，同时追溯" />
          </label>
          <button class="btn" data-testid="trace-combined" type="button" @click="loadHeritageChain()">联合追溯</button>
          <button class="link" type="button" @click="showHeritagePanel = false">收起</button>
        </div>
      </div>
      <div v-if="chainLoading" class="panel-loading">加载传承链中…</div>
      <div v-else-if="chainError" class="error-text">{{ chainError }}</div>
      <div v-else class="chain-display">
        <div class="chain-section" v-for="node in sortedChainNodes" :key="node.key || `${node.type}-${node.id}`" :data-testid="`chain-node-${node.type}-${node.id}`">
          <span class="chain-type-badge" :data-type="node.type">{{ nodeTypeLabel(node.type) }}</span>
          <span class="chain-label">{{ node.label }}</span>
          <span v-if="node.data && node.data.status" class="chain-status" :data-status="node.data.status">{{ node.data.status }}</span>
          <span v-if="node.type === 'authentication'" class="chain-cert-ref">
            证书号 {{ node.data?.登记编号 || '—' }} · 作品号 {{ node.data?.作品ID ?? '—' }}
          </span>
          <span v-else-if="node.type === 'creation_work'" class="chain-cert-ref">
            作品号 {{ node.data?.id ?? '—' }}<template v-if="node.data?.登记编号"> · 登记编号 {{ node.data.登记编号 }}</template>
          </span>
        </div>
        <div v-if="!chainNodes.length" class="empty-state">暂无传承链数据，请先建立跨模块引用</div>
        <div class="chain-edges" v-if="chainEdges.length">
          <div class="edge-item" v-for="(edge, idx) in chainEdges" :key="idx">
            {{ edge.from }} → {{ edge.to }}: {{ edge.label }}
          </div>
        </div>
      </div>

      <!-- 作品索引：同名作品按主键区分，各自列出实际绑定的证书号 -->
      <div v-if="workIndex.length" class="cert-index" data-testid="work-index">
        <h4>作品索引</h4>
        <div class="cert-card" v-for="work in workIndex" :key="work.node" :data-testid="`work-${work.work_id}`">
          <div class="cert-line">
            <strong>作品号 {{ work.work_id }}</strong>
            <span v-if="work.work_no">登记编号 {{ work.work_no }}</span>
            <span>{{ work.work_name || '—' }}</span>
            <span>证书：{{ work.certificate_ids.length ? work.certificate_ids.join('、') : '无' }}</span>
          </div>
        </div>
      </div>

      <!-- 证书索引：保护专员从这里核对作品号与证书号 -->
      <div v-if="certificateIndex.length" class="cert-index" data-testid="certificate-index">
        <h4>证书索引</h4>
        <div class="cert-card" v-for="cert in certificateIndex" :key="cert.node" :data-testid="`cert-${cert.authentication_id}`">
          <div class="cert-line">
            <strong>证书号 {{ cert.certificate_id || '—' }}</strong>
            <span>作品号 {{ cert.work_id ?? '—' }}</span>
            <span v-if="cert.work_no">登记编号 {{ cert.work_no }}</span>
            <span>{{ cert.work_name || '—' }}</span>
          </div>
          <div class="cert-paths">
            <div class="cert-path" v-for="(p, i) in cert.paths" :key="i" :data-origin="p.origin">
              来源路径（{{ p.origin }}）：{{ p.path.join(' → ') }}
            </div>
          </div>
        </div>
      </div>

      <!-- 回执签发与回查 -->
      <div class="receipt-box" data-testid="receipt-box">
        <div class="receipt-actions">
          <label class="receipt-field">
            <span>佐证工序</span>
            <input v-model="processStep" data-testid="process-step" placeholder="如：阴刻面层" />
          </label>
          <button class="btn accent" data-testid="issue-receipt" type="button" :disabled="issuingReceipt" @click="issueReceipt">
            {{ issuingReceipt ? '签发中…' : '签发技艺证书追溯回执' }}
          </button>
          <label class="receipt-field">
            <span>回执号回查</span>
            <input v-model="receiptQuery" data-testid="receipt-query" placeholder="TRC-000001" />
          </label>
          <button class="btn" data-testid="lookup-receipt" type="button" @click="lookupReceipt">回查回执</button>
        </div>
        <p v-if="receiptError" class="error-text">{{ receiptError }}</p>
        <div v-if="activeReceipt" class="receipt-result" data-testid="receipt-result">
          <div class="cert-line">
            <strong>回执 {{ activeReceipt.receipt_id }}</strong>
            <span v-if="activeReceipt.process_step">工序：{{ activeReceipt.process_step }}</span>
            <span v-if="activeReceipt.issued_at">签发：{{ activeReceipt.issued_at }}</span>
          </div>
          <table class="receipt-table">
            <thead><tr><th>证书号</th><th>作品号</th><th>作品登记编号</th><th>作品名称</th><th>当前绑定作品号</th><th>状态</th></tr></thead>
            <tbody>
              <tr v-for="cert in receiptCertificates" :key="`${cert.authentication_id}-${cert.work_id}`">
                <td>{{ cert.certificate_no || cert.certificate_id || '—' }}</td>
                <td>{{ cert.work_id ?? '—' }}</td>
                <td>{{ cert.work_no || '—' }}</td>
                <td>{{ cert.work_name || '—' }}</td>
                <td>{{ cert.current_work_id ?? '—' }}</td>
                <td :data-still-bound="String(cert.still_bound)">{{ cert.still_bound === false ? '已改绑（回执仍指向原作品号）' : '与回执一致' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </aside>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import {
  bindAuthenticationWork,
  createEntry,
  downloadEntries,
  issueHeritageReceipt,
  listEntries,
  loadHeritageChain as fetchHeritageChain,
  loadHeritageReceipt,
  moduleMeta,
  runAction as applyAction,
  verifyHeritageReceipt,
} from '@/api/backend-service'
import { fetchJson } from '@/api/client'
import type { EntryRow } from '@/data/types'

const props = defineProps<{ moduleKey: string }>()
const meta = moduleMeta(props.moduleKey)
const rows = ref<EntryRow[]>([])
const total = ref(0)
const errorMessage = ref('')
const filters = ref<Record<string, string>>({})
const filterFields = meta.fields.slice(0, 3)
const showCreate = ref(false)
const creating = ref(false)
const createValues = ref<Record<string, string>>({})

// 认证 → 作品 关联/改绑
const relationTarget = ref<EntryRow | null>(null)
const relationWorkId = ref('')
const relationError = ref('')
const relating = ref(false)

// 跨模块显示
const crossRefInfo = ref('')
const showHeritagePanel = ref(false)
const chainLoading = ref(false)
const chainError = ref('')
const chainNodes = ref<any[]>([])
const chainEdges = ref<any[]>([])
const certificateIndex = ref<any[]>([])
const workIndex = ref<any[]>([])
const chainOrigins = ref<string[]>([])
const pairedOriginId = ref('')

// 技艺证书追溯回执
const processStep = ref('')
const receiptQuery = ref('')
const issuingReceipt = ref(false)
const receiptError = ref('')
const activeReceipt = ref<any | null>(null)
const receiptCertificates = ref<any[]>([])

const NODE_TYPE_LABELS: Record<string, string> = {
  craft_category: '门类',
  artisan: '传承人',
  apprentice: '学徒',
  skill_card: '技艺',
  creation_work: '作品',
  authentication: '证书',
}

function nodeTypeLabel(type: string) {
  return NODE_TYPE_LABELS[type] || type
}

// 节点按 门类 → 技艺/传承人 → 学徒 → 作品 → 证书 展示；证书排最后，避免插在作品前面。
const NODE_ORDER = ['craft_category', 'skill_card', 'artisan', 'apprentice', 'creation_work', 'authentication']
const sortedChainNodes = computed(() =>
  [...chainNodes.value].sort(
    (a, b) => NODE_ORDER.indexOf(a.type) - NODE_ORDER.indexOf(b.type),
  ),
)

const showHeritageChainButton = computed(() =>
  ['skill_card', 'artisan'].includes(meta.key)
)
const stats = computed(() => [
  { label: meta.metrics[0], value: total.value },
  { label: meta.metrics[1], value: rows.value.filter((row) => row.status === meta.statuses[1]).length },
  {
    label: meta.metrics[2],
    value: rows.value.filter((row) => row.status === meta.statuses[meta.statuses.length - 1]).length,
  },
])
const statusSummary = computed(() =>
  meta.statuses.map((status) => ({
    status,
    count: rows.value.filter((row) => String(row.status) === status).length,
  })),
)

function resetFilters() {
  filters.value = {}
  void reload()
}

async function exportRows() {
  errorMessage.value = ''
  try {
    await downloadEntries(meta.key, filters.value)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '导出失败'
  }
}

function openCreate() {
  createValues.value = Object.fromEntries(meta.fields.map((field) => [field, '']))
  errorMessage.value = ''
  showCreate.value = true
}

function openRelation(row: EntryRow) {
  relationTarget.value = row
  relationWorkId.value = String(row['作品ID'] ?? '')
  relationError.value = ''
}

async function submitRelation() {
  if (!relationTarget.value) return
  relating.value = true
  relationError.value = ''
  try {
    const result = await bindAuthenticationWork(
      Number(relationTarget.value.id),
      Number(relationWorkId.value),
    )
    if (!result.ok) throw new Error(result.message)
    relationTarget.value = null
    await reload()
  } catch (error) {
    relationError.value = error instanceof Error ? error.message : '关联失败'
  } finally {
    relating.value = false
  }
}

async function submitCreate() {
  creating.value = true
  errorMessage.value = ''
  try {
    const result = await createEntry(meta.key, createValues.value)
    if (!result.ok) throw new Error(result.message)
    showCreate.value = false
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '登记失败'
  } finally {
    creating.value = false
  }
}

async function runAction(action: string, row: EntryRow) {
  errorMessage.value = ''
  try {
    const result = await applyAction(meta.key, Number(row.id), action)
    if (!result.ok) throw new Error(result.message)
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '操作失败'
  }
}

// 当前追溯起点：从某一行点“追溯”时绑定该行，否则用列表第一行兜底。
const traceTarget = ref<{ skill_card_id?: number; artisan_id?: number } | null>(null)

async function loadHeritageChain(row?: EntryRow) {
  if (row) {
    traceTarget.value = meta.key === 'skill_card'
      ? { skill_card_id: Number(row.id) }
      : { artisan_id: Number(row.id) }
  } else if (showHeritagePanel.value) {
    showHeritagePanel.value = false
    return
  }
  showHeritagePanel.value = true
  chainLoading.value = true
  chainError.value = ''
  receiptError.value = ''
  activeReceipt.value = null
  receiptCertificates.value = []
  try {
    const data = await fetchHeritageChain(Object.fromEntries(currentOriginParams()))
    const chain = data.chain || data
    chainNodes.value = chain.nodes || []
    chainEdges.value = chain.edges || []
    certificateIndex.value = chain.certificate_index || []
    workIndex.value = chain.work_index || []
    chainOrigins.value = chain.origins || []
  } catch (e: any) {
    chainError.value = e?.message || '传承链加载失败'
  } finally {
    chainLoading.value = false
  }
}

// 从技艺图谱入口或传承人档案入口读同一个页面，起点参数随模块切换。
function currentOriginParams(): URLSearchParams {
  const params = new URLSearchParams()
  const target = traceTarget.value
  if (target?.skill_card_id) {
    params.set('skill_card_id', String(target.skill_card_id))
  } else if (target?.artisan_id) {
    params.set('artisan_id', String(target.artisan_id))
  } else if (meta.key === 'skill_card' && rows.value.length > 0) {
    params.set('skill_card_id', String((rows.value[0] as any).id || 1))
  } else if (meta.key === 'artisan' && rows.value.length > 0) {
    params.set('artisan_id', String((rows.value[0] as any).id || 1))
  }
  // 联合追溯：再带一个另一类起点，同一份证书仍只出现一次，但两条来源路径各自保留。
  const paired = pairedOriginId.value.trim()
  if (paired) {
    if (meta.key === 'skill_card') params.set('artisan_id', paired)
    else params.set('skill_card_id', paired)
  }
  return params
}

async function issueReceipt() {
  issuingReceipt.value = true
  receiptError.value = ''
  try {
    const params = Object.fromEntries(currentOriginParams())
    const data = await issueHeritageReceipt({
      ...params,
      process_step: processStep.value,
      operator: '保护专员',
    })
    activeReceipt.value = data.receipt
    receiptCertificates.value = data.receipt?.certificates || []
    receiptQuery.value = data.receipt?.receipt_id || ''
    await refreshReceiptBinding()
  } catch (e: any) {
    receiptError.value = e?.message || '回执签发失败'
  } finally {
    issuingReceipt.value = false
  }
}

async function lookupReceipt() {
  receiptError.value = ''
  if (!receiptQuery.value.trim()) {
    receiptError.value = '请输入回执号'
    return
  }
  try {
    const data = await loadHeritageReceipt(receiptQuery.value.trim())
    activeReceipt.value = data.receipt
    receiptCertificates.value = data.receipt?.certificates || []
    await refreshReceiptBinding()
  } catch (e: any) {
    activeReceipt.value = null
    receiptCertificates.value = []
    receiptError.value = e?.message || '回执回查失败'
  }
}

// 回执本身冻结作品号；这里只用 verify 接口补上“当前证书绑定到哪件作品”的对照信息。
async function refreshReceiptBinding() {
  if (!activeReceipt.value?.receipt_id) return
  try {
    const data = await verifyHeritageReceipt(activeReceipt.value.receipt_id)
    receiptCertificates.value = data.certificates || receiptCertificates.value
  } catch {
    // 对照信息读取失败不影响展示回执原件
  }
}

async function reload() {
  errorMessage.value = ''
  try {
    const payload = await listEntries(meta.key, filters.value)
    rows.value = payload.items
    total.value = payload.total
    // 显示跨模块引用提示
    loadCrossRefInfo()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '业务列表读取失败'
  }
}

async function loadCrossRefInfo() {
  try {
    const data = await fetchJson<any>('/api/cross/overview-refs')
    const links = data.cross_links
    if (!links) return
    const infoParts: string[] = []
    if (meta.key === 'artisan' && links.artisan_with_category !== undefined) infoParts.push(`${links.artisan_with_category} 位传承人已关联门类`)
    if (meta.key === 'apprentice' && links.apprentice_with_artisan !== undefined) infoParts.push(`${links.apprentice_with_artisan} 位学徒已关联师傅`)
    if (meta.key === 'skill_card' && links.skill_card_with_category !== undefined) infoParts.push(`${links.skill_card_with_category} 项技艺已归入门类`)
    if (meta.key === 'raw_material' && links.raw_material_with_skill !== undefined) infoParts.push(`${links.raw_material_with_skill} 批原料已关联技艺`)
    if (meta.key === 'tooling' && links.tooling_with_skill !== undefined) infoParts.push(`${links.tooling_with_skill} 件工具已关联技艺`)
    if (meta.key === 'creation_work' && links.creation_work_with_relations !== undefined) infoParts.push(`${links.creation_work_with_relations} 件作品已关联技艺和传承人`)
    if (meta.key === 'authentication' && links.authentication_with_work !== undefined) infoParts.push(`${links.authentication_with_work} 条认证已关联作品`)
    crossRefInfo.value = infoParts.length ? '跨模块引用: ' + infoParts.join('；') : ''
  } catch {
    crossRefInfo.value = ''
  }
}

onMounted(reload)
</script>
