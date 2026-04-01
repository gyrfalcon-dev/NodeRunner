import type { JourneyPayload } from "@/lib/types";

interface ProgressionPanelProps {
  journey: JourneyPayload | null;
  message: string;
}

export function ProgressionPanel({ journey, message }: ProgressionPanelProps) {
  if (!journey) {
    return <section className="border border-white/10 bg-[#151a24] p-4 text-slate-100 shadow-brutal">Loading progress...</section>;
  }

  return (
    <section className="space-y-4 border border-white/10 bg-[#151a24] p-4 text-slate-100 shadow-brutal">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-xs uppercase tracking-[0.24em] text-cyan-300">Journey Progress</p>
          <h2 className="mt-1 text-xl font-semibold">{journey.completion_percent}% complete</h2>
        </div>
        <div className="border border-cyan-400/30 bg-cyan-400/10 px-3 py-2 text-sm text-cyan-200">
          Active tasks: {journey.active_progress_count}
        </div>
      </div>

      <div className="grid gap-2 md:grid-cols-3">
        <Stat label="Current Step" value={journey.current_focus} />
        <Stat label="Project Progress" value={`${journey.completion_percent}%`} />
        <Stat label="Momentum" value={journey.streak_message} />
      </div>

      <div className="space-y-2">
        <p className="text-xs uppercase tracking-[0.2em] text-cyan-300">Milestones</p>
        <div className="grid gap-2">
          {journey.milestones.map((milestone) => (
            <div key={milestone.title} className="border border-white/10 bg-[#0d1118] p-2.5">
              <div className="flex items-center justify-between gap-4">
                <p className="text-sm font-medium">{milestone.title}</p>
                <span className="text-xs uppercase tracking-[0.16em] text-slate-400">
                  {milestone.completed_tasks}/{milestone.total_tasks}
                </span>
              </div>
              <div className="mt-3 h-3 border border-white/10 bg-[#0a0d12]">
                <div
                  className="h-full bg-gradient-to-r from-cyan-400 to-emerald-400"
                  style={{
                    width: `${milestone.total_tasks ? (milestone.completed_tasks / milestone.total_tasks) * 100 : 0}%`,
                  }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="border border-white/10 bg-[#0d1118] p-2.5 text-sm text-slate-300">{message}</div>
    </section>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="border border-white/10 bg-[#0d1118] p-2.5">
      <p className="text-xs uppercase tracking-[0.18em] text-slate-400">{label}</p>
      <p className="mt-2 text-sm text-slate-200">{value}</p>
    </div>
  );
}
