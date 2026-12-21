import { readData } from './api'

export type FlowGraphNode = { key: string; type: string; title: string; role?: string; capability?: string; outcome?: string }
export type FlowGraph = {
  id: number; flow_key: string; version: number; title: string; start: string
  nodes: FlowGraphNode[]; edges: { source: string; target: string; label: string }[]
}
export type FlowRunView = {
  id: number; project_id: number; flow_version_id: number; flow_key: string; version: number; status: string
  outcome: string | null; simulation: boolean; path: { node: string; visit: number; entered_at: string }[]
}

export const getRun = (runId: number) => readData<FlowRunView>(`/api/v1/runs/${runId}`)
export const getFlowGraph = (versionId: number) => readData<FlowGraph>(`/api/v1/flow-versions/${versionId}/graph`)
