import type { Edge, Node } from "@xyflow/react";

import type { TaskEdge, TaskNode } from "./types";

const STATUS_COLOR: Record<TaskNode["status"], string> = {
  locked: "#475569",
  available: "#38bdf8",
  in_progress: "#f59e0b",
  completed: "#34d399",
};

export function toFlowNodes(nodes: TaskNode[]): Node[] {
  return nodes.map((node, index) => ({
    id: String(node.id),
    position: {
      x: (index % 4) * 260,
      y: Math.floor(index / 4) * 170,
    },
    style: {
      width: 220,
      borderRadius: 0,
      border: `2px solid ${STATUS_COLOR[node.status]}`,
      background: "#111827",
      color: "#e2e8f0",
      boxShadow: "8px 8px 0 rgba(0,0,0,0.25)",
      whiteSpace: "pre-wrap",
    },
    data: {
      label: `${node.title}\n${node.estimate_minutes}m / difficulty ${node.difficulty_score.toFixed(1)}`,
    },
  }));
}

export function toFlowEdges(edges: TaskEdge[]): Edge[] {
  return edges.map((edge) => ({
    id: String(edge.id),
    source: String(edge.source_node_id),
    target: String(edge.target_node_id),
    style: {
      stroke: "#38bdf8",
      strokeWidth: 2,
    },
  }));
}
