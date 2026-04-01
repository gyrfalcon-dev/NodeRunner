"use client";

import { Background, Controls, MiniMap, ReactFlow } from "@xyflow/react";
import "@xyflow/react/dist/style.css";

import { toFlowEdges, toFlowNodes } from "@/lib/graph-layout";
import type { TaskEdge, TaskNode } from "@/lib/types";

interface NetworkMapProps {
  nodes: TaskNode[];
  edges: TaskEdge[];
  onNodeSelect: (nodeId: number) => void;
}

export function NetworkMap({ nodes, edges, onNodeSelect }: NetworkMapProps) {
  return (
    <div className="h-[520px] w-full border border-white/10 bg-[#111827] shadow-brutal">
      <ReactFlow
        fitView
        nodes={toFlowNodes(nodes)}
        edges={toFlowEdges(edges)}
        onNodeClick={(_, node) => onNodeSelect(Number(node.id))}
      >
        <Background color="#1e293b" gap={20} />
        <MiniMap style={{ backgroundColor: "#020617" }} />
        <Controls />
      </ReactFlow>
    </div>
  );
}
