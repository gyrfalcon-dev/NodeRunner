import type { TaskNode } from "@/lib/types";

export function ArchivePanel({ nodes }: { nodes: TaskNode[] }) {
  return (
    <section className="border border-white/10 bg-[#151a24] p-4 text-slate-100 shadow-brutal">
      <p className="text-xs uppercase tracking-[0.24em] text-cyan-300">Completed Wins</p>
      <div className="mt-4 grid gap-3">
        {nodes.length ? (
          nodes.map((node) => (
            <div key={node.id} className="border border-white/10 bg-[#0d1118] p-3">
              <div className="flex items-center justify-between gap-4">
                <p>{node.title}</p>
                <span className="text-xs uppercase tracking-[0.16em] text-emerald-300">Done</span>
              </div>
              <p className="mt-2 text-xs text-slate-400">
                {node.completed_at ? new Date(node.completed_at).toLocaleString() : "No completion timestamp"}
              </p>
            </div>
          ))
        ) : (
          <div className="border border-dashed border-white/10 bg-[#0d1118] p-4 text-sm text-slate-400">
            Finished tasks will land here so you can see how far you have come.
          </div>
        )}
      </div>
    </section>
  );
}
