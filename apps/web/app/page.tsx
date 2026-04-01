"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";

import { api } from "@/lib/api";
import type {
  BoardPayload,
  BoardStatus,
  JournalPayload,
  JourneyPayload,
  MilestoneBoardGroup,
  OutlinePayload,
  TaskNode,
} from "@/lib/types";

type Priority = "low" | "medium" | "high";
type ViewMode = "board" | "outline" | "journal";

export default function HomePage() {
  const [board, setBoard] = useState<BoardPayload | null>(null);
  const [outline, setOutline] = useState<OutlinePayload | null>(null);
  const [journey, setJourney] = useState<JourneyPayload | null>(null);
  const [journal, setJournal] = useState<JournalPayload | null>(null);
  const [selectedTaskId, setSelectedTaskId] = useState<number | null>(null);
  const [view, setView] = useState<ViewMode>("board");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void bootstrap();
  }, []);

  const selectedTask = useMemo(() => {
    if (!board) return null;
    return findTaskById(allTasks(board), selectedTaskId);
  }, [board, selectedTaskId]);

  async function bootstrap() {
    try {
      setLoading(true);
      const projects = await api.getProjects();
      if (projects.length === 0) {
        setBoard(null);
        setOutline(null);
        setJourney(null);
        setJournal(null);
        setSelectedTaskId(null);
        return;
      }
      await loadProject(projects[0].id);
    } catch (caught) {
      setError(getErrorMessage(caught));
    } finally {
      setLoading(false);
    }
  }

  async function loadProject(projectId: number) {
    const [boardPayload, outlinePayload, journeyPayload, journalPayload] = await Promise.all([
      api.getBoard(projectId),
      api.getOutline(projectId),
      api.getJourney(projectId),
      api.getJournal(projectId),
    ]);
    setBoard(boardPayload);
    setOutline(outlinePayload);
    setJourney(journeyPayload);
    setJournal(journalPayload);
    setSelectedTaskId((current) => current ?? boardPayload.highlighted_task_id ?? firstTaskId(boardPayload) ?? null);
  }

  async function handleCreatePlan(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const formData = new FormData(form);
    const goal = String(formData.get("goal") || "").trim();
    const deadline = String(formData.get("deadline") || "").trim() || undefined;
    const weeklyHoursValue = String(formData.get("weeklyHours") || "").trim();
    const weeklyHours = weeklyHoursValue ? Number(weeklyHoursValue) : undefined;
    const priority = (String(formData.get("priority")) || "medium") as Priority;

    if (!goal) {
      setError("Write the project goal first.");
      return;
    }

    try {
      setError(null);
      setLoading(true);
      const result = await api.generatePlan(goal, deadline, weeklyHours, priority);
      form.reset();
      await loadProject(result.project.id);
    } catch (caught) {
      setError(getErrorMessage(caught));
    } finally {
      setLoading(false);
    }
  }

  async function handleCreateMilestone(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!board) return;
    const form = event.currentTarget;
    const formData = new FormData(form);
    const title = String(formData.get("title") || "").trim();
    if (!title) return;

    try {
      await api.createMilestone(board.project.id, title, board.milestones.length);
      form.reset();
      await loadProject(board.project.id);
    } catch (caught) {
      setError(getErrorMessage(caught));
    }
  }

  async function handleCreateItem(
    event: FormEvent<HTMLFormElement>,
    options: { parentId?: number | null; milestoneId?: number | null; itemType?: "objective" | "subobjective" | "checklist" },
  ) {
    event.preventDefault();
    if (!board) return;
    const form = event.currentTarget;
    const formData = new FormData(form);
    const title = String(formData.get("title") || "").trim();
    if (!title) return;

    try {
      await api.createNode(board.project.id, title, {
        milestoneId: options.milestoneId ?? selectedTask?.milestone_id ?? null,
        parentId: options.parentId ?? null,
        itemType: options.itemType ?? "objective",
        estimateMinutes: options.itemType === "checklist" ? 0 : 45,
        description: String(formData.get("description") || "").trim() || undefined,
      });
      form.reset();
      await loadProject(board.project.id);
    } catch (caught) {
      setError(getErrorMessage(caught));
    }
  }

  async function handleMoveTask(task: TaskNode, boardStatus: BoardStatus) {
    if (!board) return;
    try {
      await api.moveNode(task.id, boardStatus);
      await loadProject(board.project.id);
    } catch (caught) {
      setError(getErrorMessage(caught));
    }
  }

  async function handleSaveProgress(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!board || !selectedTask) return;
    const formData = new FormData(event.currentTarget);
    const progressPercent = Number(String(formData.get("progressPercent") || selectedTask.progress_percent));
    const progressNote = String(formData.get("progressNote") || "").trim();

    try {
      await api.updateTaskProgress(selectedTask.id, progressPercent, progressNote || undefined);
      await loadProject(board.project.id);
    } catch (caught) {
      setError(getErrorMessage(caught));
    }
  }

  async function handleQuickAdvance(task: TaskNode) {
    const nextStatus: BoardStatus =
      task.board_status === "todo" ? "in_progress" : task.board_status === "in_progress" ? "done" : "done";
    await handleMoveTask(task, nextStatus);
  }

  async function handleChecklistToggle(task: TaskNode) {
    if (!board) return;
    try {
      if (task.board_status === "done") {
        await api.updateTaskProgress(task.id, 0, task.progress_note || undefined);
      } else {
        await api.moveNode(task.id, "done");
      }
      await loadProject(board.project.id);
    } catch (caught) {
      setError(getErrorMessage(caught));
    }
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-[1900px] flex-col gap-4 px-3 py-3 lg:px-5">
      <header className="border border-white/10 bg-[#0c111b] px-4 py-3 text-slate-100 shadow-brutal">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="min-w-0">
            <h1 className="truncate text-lg font-semibold">{board?.project.title ?? "NodeRunner"}</h1>
            <p className="mt-1 text-sm text-slate-400">
              {journey ? `${journey.completion_percent}% complete | ${journey.current_focus}` : "Plan a project, break it down, and move it forward."}
            </p>
          </div>
          {board ? (
            <div className="flex flex-wrap items-center gap-2">
              <ViewTabs view={view} onChange={setView} />
              <form className="flex gap-2" onSubmit={(event) => void handleCreateMilestone(event)}>
                <input
                  name="title"
                  className="min-w-[170px] border border-white/10 bg-[#06090f] px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-400/50"
                  placeholder="New milestone"
                />
                <button className="border border-white/10 bg-[#121927] px-3 py-2 text-xs uppercase tracking-[0.16em] text-slate-200">Add</button>
              </form>
            </div>
          ) : null}
        </div>
      </header>

      {error ? <Banner tone="danger" message={error} /> : null}
      {loading ? <Banner tone="neutral" message="Loading workspace..." /> : null}

      {!board ? (
        <section className="grid gap-4 xl:grid-cols-[1.4fr_0.9fr]">
          <PlanStarter onSubmit={handleCreatePlan} />
          <section className="border border-white/10 bg-[#0c111b] p-6 text-slate-100 shadow-brutal">
            <p className="text-xs uppercase tracking-[0.24em] text-cyan-300">What Changes Here</p>
            <div className="mt-4 grid gap-3">
              <MiniCard title="Board-first" body="The workspace is the product. Tasks live right where you work on them." />
              <MiniCard title="Inline checkoffs" body="Checklist progress happens on the card itself, not buried in a separate side panel." />
              <MiniCard title="More game feel" body="Milestones, focus quests, streaks, and visible runs make progress feel more alive." />
            </div>
          </section>
        </section>
      ) : (
        <>
          <section className="grid gap-3 xl:grid-cols-[1.3fr_1fr_1fr_1fr]">
            <StatCard label="Focus Quest" value={journey?.current_focus ?? "Pick a task"} subtext="Main objective to push next" accent="cyan" />
            <StatCard label="Momentum" value={`${journey?.active_progress_count ?? 0} active`} subtext={journey?.streak_message ?? "Keep the next step visible."} accent="emerald" />
            <StatCard label="Boss Objectives" value={String(journey?.boss_objectives.length ?? 0)} subtext="Big goals made of smaller wins" accent="amber" />
            <QuickAddCard onSubmit={(event) => void handleCreateItem(event, {})} />
          </section>

          <section className="border border-white/10 bg-[#0c111b] p-3 text-slate-100 shadow-brutal">
            {view === "board" ? (
              <div className="grid gap-4">
                {board.milestones.map((group) => (
                  <MilestoneSection
                    key={group.milestone.id}
                    group={group}
                    selectedTaskId={selectedTaskId}
                    onSelectTask={(task) => setSelectedTaskId(task.id)}
                    onMoveTask={handleMoveTask}
                    onQuickAdvance={handleQuickAdvance}
                    onChecklistToggle={handleChecklistToggle}
                    onAddObjective={(event) => void handleCreateItem(event, { milestoneId: group.milestone.id, itemType: "objective" })}
                  />
                ))}
              </div>
            ) : null}

            {view === "outline" && outline ? (
              <div className="grid gap-4">
                {outline.milestones.map((group) => (
                  <section key={group.milestone.id} className="border border-white/10 bg-[#090d14] p-4">
                    <div className="mb-3">
                      <h2 className="text-lg font-semibold">{group.milestone.title}</h2>
                      <p className="text-sm text-slate-400">{group.completion_percent}% complete</p>
                    </div>
                    <div className="grid gap-2">
                      {group.root_items.length ? (
                        group.root_items.map((task) => (
                          <OutlineNode key={task.id} task={task} depth={0} selectedTaskId={selectedTaskId} onSelect={setSelectedTaskId} />
                        ))
                      ) : (
                        <EmptyState label="No objectives yet" />
                      )}
                    </div>
                  </section>
                ))}
              </div>
            ) : null}

            {view === "journal" && journal ? (
              <section className="grid gap-3">
                <div className="border border-white/10 bg-[#090d14] p-4">
                  <p className="text-xs uppercase tracking-[0.22em] text-cyan-300">Session Chronicle</p>
                  <p className="mt-2 text-sm text-slate-400">{journal.recap}</p>
                </div>
                {journal.entries.length ? (
                  journal.entries.map((entry, index) => (
                    <div key={`${entry.created_at}-${index}`} className="border border-white/10 bg-[#090d14] p-3">
                      <div className="flex items-center justify-between gap-3">
                        <span className="text-sm font-medium text-slate-100">{entry.title}</span>
                        <span className="text-xs text-slate-500">{formatDate(entry.created_at)}</span>
                      </div>
                      <p className="mt-2 text-sm text-slate-400">{entry.detail || "Progress logged."}</p>
                    </div>
                  ))
                ) : (
                  <EmptyState label="No recent session events yet" />
                )}
              </section>
            ) : null}
          </section>

          {selectedTask ? (
            <TaskModal
              task={selectedTask}
              onClose={() => setSelectedTaskId(null)}
              onSaveProgress={(event) => void handleSaveProgress(event)}
              onCreateChild={(event) => void handleCreateItem(event, { parentId: selectedTask.id, itemType: "subobjective" })}
              onCreateChecklist={(event) => void handleCreateItem(event, { parentId: selectedTask.id, itemType: "checklist" })}
              onSelectChild={setSelectedTaskId}
              onChecklistToggle={handleChecklistToggle}
              onQuickAdvance={handleQuickAdvance}
            />
          ) : null}
        </>
      )}
    </main>
  );
}

function ViewTabs({ view, onChange }: { view: ViewMode; onChange: (view: ViewMode) => void }) {
  const views: ViewMode[] = ["board", "outline", "journal"];
  return (
    <div className="flex items-center gap-1 border border-white/10 bg-[#06090f] p-1">
      {views.map((item) => (
        <button
          key={item}
          type="button"
          className={`px-3 py-2 text-xs uppercase tracking-[0.16em] ${item === view ? "bg-cyan-400/10 text-cyan-200" : "text-slate-400"}`}
          onClick={() => onChange(item)}
        >
          {item}
        </button>
      ))}
    </div>
  );
}

function StatCard({
  label,
  value,
  subtext,
  accent,
}: {
  label: string;
  value: string;
  subtext: string;
  accent: "cyan" | "emerald" | "amber";
}) {
  const accentClass =
    accent === "emerald" ? "text-emerald-300" : accent === "amber" ? "text-amber-300" : "text-cyan-300";
  return (
    <section className="border border-white/10 bg-[#0c111b] p-4 text-slate-100 shadow-brutal">
      <p className="text-xs uppercase tracking-[0.22em] text-slate-500">{label}</p>
      <p className={`mt-3 text-xl font-semibold ${accentClass}`}>{value}</p>
      <p className="mt-2 text-sm text-slate-400">{subtext}</p>
    </section>
  );
}

function QuickAddCard({ onSubmit }: { onSubmit: (event: FormEvent<HTMLFormElement>) => Promise<void> }) {
  return (
    <form className="grid gap-2 border border-white/10 bg-[#0c111b] p-4 text-slate-100 shadow-brutal" onSubmit={(event) => void onSubmit(event)}>
      <p className="text-xs uppercase tracking-[0.22em] text-slate-500">Quick Add</p>
      <input
        name="title"
        className="border border-white/10 bg-[#06090f] px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-400/50"
        placeholder="Add objective"
      />
      <button className="border border-cyan-400/30 bg-cyan-400/10 px-3 py-2 text-xs uppercase tracking-[0.16em] text-cyan-200">
        Add to workspace
      </button>
    </form>
  );
}

function MilestoneSection({
  group,
  selectedTaskId,
  onSelectTask,
  onMoveTask,
  onQuickAdvance,
  onChecklistToggle,
  onAddObjective,
}: {
  group: MilestoneBoardGroup;
  selectedTaskId: number | null;
  onSelectTask: (task: TaskNode) => void;
  onMoveTask: (task: TaskNode, boardStatus: BoardStatus) => Promise<void>;
  onQuickAdvance: (task: TaskNode) => Promise<void>;
  onChecklistToggle: (task: TaskNode) => Promise<void>;
  onAddObjective: (event: FormEvent<HTMLFormElement>) => Promise<void>;
}) {
  return (
    <section className="border border-white/10 bg-[#090d14] p-4">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold">{group.milestone.title}</h2>
          <p className="mt-1 text-sm text-slate-400">
            {group.completion_percent}% complete | {group.momentum_label}
          </p>
        </div>
        <form className="flex gap-2" onSubmit={(event) => void onAddObjective(event)}>
          <input
            name="title"
            className="min-w-[180px] border border-white/10 bg-[#06090f] px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-400/50"
            placeholder="Add objective"
          />
          <button className="border border-white/10 bg-[#121927] px-3 py-2 text-xs uppercase tracking-[0.14em] text-slate-200">Add</button>
        </form>
      </div>
      <div className="grid gap-3 xl:grid-cols-3">
        {group.columns.map((column) => (
          <section key={column.key} className="border border-white/10 bg-[#0c111b] p-3">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-medium text-slate-200">{column.title}</h3>
              <span className="text-xs text-slate-500">{column.tasks.length}</span>
            </div>
            <div className="mt-3 grid gap-3">
              {column.tasks.length ? (
                column.tasks.map((task) => (
                  <TaskCard
                    key={task.id}
                    task={task}
                    active={selectedTaskId === task.id}
                    onSelect={onSelectTask}
                    onMoveTask={onMoveTask}
                    onQuickAdvance={onQuickAdvance}
                    onChecklistToggle={onChecklistToggle}
                  />
                ))
              ) : (
                <EmptyState label="Nothing here yet" />
              )}
            </div>
          </section>
        ))}
      </div>
    </section>
  );
}

function Banner({ tone, message }: { tone: "danger" | "neutral"; message: string }) {
  const toneClass = tone === "danger" ? "border-red-400/40 bg-red-500/10 text-red-200" : "border-white/10 bg-[#0c111b] text-slate-300";
  return <div className={`border px-4 py-3 text-sm shadow-brutal ${toneClass}`}>{message}</div>;
}

function TaskCard({
  task,
  active,
  onSelect,
  onMoveTask,
  onQuickAdvance,
  onChecklistToggle,
}: {
  task: TaskNode;
  active: boolean;
  onSelect: (task: TaskNode) => void;
  onMoveTask: (task: TaskNode, boardStatus: BoardStatus) => Promise<void>;
  onQuickAdvance: (task: TaskNode) => Promise<void>;
  onChecklistToggle: (task: TaskNode) => Promise<void>;
}) {
  void onMoveTask;
  const childObjectives = task.children.filter((child) => child.item_type !== "checklist");
  const checklist = flattenChecklist(task);
  const checklistPreview = checklist.slice(0, 4);
  const completedChecks = checklist.filter((item) => item.board_status === "done").length;

  return (
    <article className={`border p-3 transition ${active ? "border-cyan-400/50 bg-[#101826]" : "border-white/10 bg-[#06090f] hover:border-cyan-400/25"}`}>
      <div className="flex items-start justify-between gap-3">
        <button type="button" className="min-w-0 flex-1 text-left" onClick={() => onSelect(task)}>
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="text-sm font-medium text-slate-100">{task.title}</p>
              <p className="mt-1 text-xs text-slate-500">
                {childObjectives.length ? `${childObjectives.length} steps` : "Standalone"} {checklist.length ? `| ${completedChecks}/${checklist.length} checks` : ""}
              </p>
            </div>
            <span className="text-xs text-slate-500">{task.progress_percent}%</span>
          </div>
        </button>
        <button
          type="button"
          className="border border-white/10 bg-[#121927] px-2 py-1 text-[11px] uppercase tracking-[0.14em] text-slate-300"
          onClick={() => void onQuickAdvance(task)}
        >
          {task.board_status === "todo" ? "Start" : task.board_status === "in_progress" ? "Finish" : "Done"}
        </button>
      </div>
      <div className="mt-3 h-1.5 overflow-hidden border border-white/10 bg-[#090d14]">
        <div className="h-full bg-gradient-to-r from-cyan-400 via-emerald-400 to-amber-300" style={{ width: `${task.progress_percent}%` }} />
      </div>
      {childObjectives.length ? (
        <div className="mt-3 flex flex-wrap gap-2">
          {childObjectives.slice(0, 3).map((child) => (
            <button
              key={child.id}
              type="button"
              className="border border-white/10 bg-[#0c111b] px-2 py-1 text-[11px] text-slate-300 hover:border-cyan-400/30"
              onClick={() => onSelect(child)}
            >
              {child.title}
            </button>
          ))}
        </div>
      ) : null}
      {checklistPreview.length ? (
        <div className="mt-3 grid gap-1.5">
          {checklistPreview.map((item) => (
            <label key={item.id} className="flex items-center gap-2 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={item.board_status === "done"}
                onChange={() => void onChecklistToggle(item)}
                className="h-3.5 w-3.5 accent-emerald-400"
              />
              <span className={item.board_status === "done" ? "text-slate-500 line-through" : ""}>{item.title}</span>
            </label>
          ))}
        </div>
      ) : null}
    </article>
  );
}

function TaskModal({
  task,
  onClose,
  onSaveProgress,
  onCreateChild,
  onCreateChecklist,
  onSelectChild,
  onChecklistToggle,
  onQuickAdvance,
}: {
  task: TaskNode;
  onClose: () => void;
  onSaveProgress: (event: FormEvent<HTMLFormElement>) => Promise<void>;
  onCreateChild: (event: FormEvent<HTMLFormElement>) => Promise<void>;
  onCreateChecklist: (event: FormEvent<HTMLFormElement>) => Promise<void>;
  onSelectChild: (taskId: number | null) => void;
  onChecklistToggle: (task: TaskNode) => Promise<void>;
  onQuickAdvance: (task: TaskNode) => Promise<void>;
}) {
  const checklistItems = flattenChecklist(task);
  const childObjectives = task.children.filter((child) => child.item_type !== "checklist");

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/60 p-4 backdrop-blur-sm" onClick={onClose}>
      <div className="max-h-[90vh] w-full max-w-3xl overflow-y-auto border border-white/10 bg-[#0c111b] p-5 text-slate-100 shadow-brutal" onClick={(event) => event.stopPropagation()}>
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0">
            <p className="text-xs uppercase tracking-[0.22em] text-cyan-300">{task.item_type}</p>
            <h2 className="mt-2 text-2xl font-semibold">{task.title}</h2>
            <p className="mt-2 text-sm text-slate-400">{task.description || "No notes yet."}</p>
          </div>
          <button type="button" className="border border-white/10 bg-[#121927] px-3 py-2 text-xs uppercase tracking-[0.16em] text-slate-300" onClick={onClose}>
            Close
          </button>
        </div>

        <div className="mt-5 grid gap-4 lg:grid-cols-[1.1fr_0.9fr]">
          <div className="space-y-4">
            <section className="border border-white/10 bg-[#090d14] p-4">
              <div className="flex items-center justify-between gap-3">
                <p className="text-sm font-medium text-slate-200">Progress</p>
                <div className="flex items-center gap-2">
                  <span className="text-sm text-cyan-300">{task.progress_percent}%</span>
                  <button
                    type="button"
                    className="border border-white/10 bg-[#121927] px-2 py-1 text-[11px] uppercase tracking-[0.14em] text-slate-300"
                    onClick={() => void onQuickAdvance(task)}
                  >
                    {task.board_status === "todo" ? "Start" : task.board_status === "in_progress" ? "Finish" : "Done"}
                  </button>
                </div>
              </div>
              <div className="mt-3 h-2 overflow-hidden border border-white/10 bg-[#06090f]">
                <div className="h-full bg-gradient-to-r from-cyan-400 via-emerald-400 to-amber-300" style={{ width: `${task.progress_percent}%` }} />
              </div>
              {task.children.length === 0 ? (
                <form className="mt-4 space-y-3" onSubmit={(event) => void onSaveProgress(event)}>
                  <input name="progressPercent" type="range" min={0} max={100} defaultValue={task.progress_percent} className="w-full accent-cyan-400" />
                  <textarea
                    name="progressNote"
                    rows={4}
                    defaultValue={task.progress_note || ""}
                    className="w-full border border-white/10 bg-[#06090f] px-3 py-3 text-sm text-slate-100 outline-none focus:border-cyan-400/50"
                    placeholder="What changed? What's next?"
                  />
                  <button className="w-full border border-cyan-400/30 bg-cyan-400/10 px-4 py-2.5 text-sm uppercase tracking-[0.16em] text-cyan-200">
                    Save progress
                  </button>
                </form>
              ) : (
                <p className="mt-4 text-sm text-slate-400">This objective fills from the steps and checklist items under it.</p>
              )}
            </section>

            <section className="border border-white/10 bg-[#090d14] p-4">
              <p className="text-sm font-medium text-slate-200">Checklist</p>
              <div className="mt-3 grid gap-2">
                {checklistItems.length ? (
                  checklistItems.map((item) => (
                    <label key={item.id} className="flex items-center gap-2 text-sm text-slate-300">
                      <input
                        type="checkbox"
                        checked={item.board_status === "done"}
                        onChange={() => void onChecklistToggle(item)}
                        className="h-4 w-4 accent-emerald-400"
                      />
                      <span className={item.board_status === "done" ? "text-slate-500 line-through" : ""}>{item.title}</span>
                    </label>
                  ))
                ) : (
                  <EmptyState label="No checklist items yet" />
                )}
              </div>
            </section>
          </div>
          <div className="space-y-4">
            <section className="border border-white/10 bg-[#090d14] p-4">
              <p className="text-sm font-medium text-slate-200">Steps</p>
              <div className="mt-3 grid gap-2">
                {childObjectives.length ? (
                  childObjectives.map((child) => (
                    <button
                      key={child.id}
                      type="button"
                      className="flex items-center justify-between gap-3 border border-white/10 bg-[#06090f] px-3 py-2 text-left hover:border-cyan-400/30"
                      onClick={() => onSelectChild(child.id)}
                    >
                      <span className="text-sm text-slate-200">{child.title}</span>
                      <span className="text-xs text-slate-500">{child.progress_percent}%</span>
                    </button>
                  ))
                ) : (
                  <EmptyState label="No child objectives yet" />
                )}
              </div>
            </section>

            <form className="grid gap-2 border border-white/10 bg-[#090d14] p-4" onSubmit={(event) => void onCreateChild(event)}>
              <p className="text-xs uppercase tracking-[0.16em] text-slate-500">Add step</p>
              <input
                name="title"
                className="border border-white/10 bg-[#06090f] px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-400/50"
                placeholder="New child objective"
              />
              <button className="border border-white/10 bg-[#121927] px-3 py-2 text-xs uppercase tracking-[0.14em] text-slate-200">Add step</button>
            </form>

            <form className="grid gap-2 border border-white/10 bg-[#090d14] p-4" onSubmit={(event) => void onCreateChecklist(event)}>
              <p className="text-xs uppercase tracking-[0.16em] text-slate-500">Add checklist item</p>
              <input
                name="title"
                className="border border-white/10 bg-[#06090f] px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-400/50"
                placeholder="New checklist item"
              />
              <button className="border border-white/10 bg-[#121927] px-3 py-2 text-xs uppercase tracking-[0.14em] text-slate-200">Add check</button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
}

function OutlineNode({
  task,
  depth,
  selectedTaskId,
  onSelect,
}: {
  task: TaskNode;
  depth: number;
  selectedTaskId: number | null;
  onSelect: (taskId: number | null) => void;
}) {
  return (
    <div>
      <button
        type="button"
        className={`flex w-full items-center justify-between gap-3 border px-3 py-2 text-left ${
          selectedTaskId === task.id ? "border-cyan-400/50 bg-[#101826]" : "border-white/10 bg-[#06090f]"
        }`}
        onClick={() => onSelect(task.id)}
        style={{ marginLeft: `${depth * 18}px` }}
      >
        <span className="text-sm text-slate-200">{task.title}</span>
        <span className="text-xs text-slate-500">{task.progress_percent}%</span>
      </button>
      {task.children.length
        ? task.children.map((child) => <OutlineNode key={child.id} task={child} depth={depth + 1} selectedTaskId={selectedTaskId} onSelect={onSelect} />)
        : null}
    </div>
  );
}

function PlanStarter({ onSubmit }: { onSubmit: (event: FormEvent<HTMLFormElement>) => Promise<void> }) {
  return (
    <section className="border border-white/10 bg-[#0c111b] p-6 text-slate-100 shadow-brutal">
      <p className="text-xs uppercase tracking-[0.24em] text-cyan-300">Start Here</p>
      <h1 className="mt-3 text-3xl font-semibold">Build a workspace that feels closer to a campaign board than a plain task app</h1>
      <p className="mt-3 text-sm text-slate-400">
        Describe what you are building. We'll create milestones and starter objectives you can shape into a real working board.
      </p>
      <form className="mt-5 grid gap-4" onSubmit={(event) => void onSubmit(event)}>
        <textarea
          name="goal"
          rows={5}
          className="w-full border border-white/10 bg-[#06090f] px-4 py-4 text-sm text-slate-100 outline-none focus:border-cyan-400/50"
          placeholder="Example: I'm making a multiplayer game with a shop, several minigames, and announcer audio."
        />
        <div className="grid gap-4 md:grid-cols-3">
          <input
            name="deadline"
            className="border border-white/10 bg-[#06090f] px-3 py-3 text-sm text-slate-100 outline-none focus:border-cyan-400/50"
            placeholder="Deadline, if any"
          />
          <input
            name="weeklyHours"
            type="number"
            min={1}
            max={80}
            className="border border-white/10 bg-[#06090f] px-3 py-3 text-sm text-slate-100 outline-none focus:border-cyan-400/50"
            placeholder="Hours per week"
          />
          <select
            name="priority"
            defaultValue="medium"
            className="border border-white/10 bg-[#06090f] px-3 py-3 text-sm text-slate-100 outline-none focus:border-cyan-400/50"
          >
            <option value="low">Steady pace</option>
            <option value="medium">Balanced push</option>
            <option value="high">Need momentum fast</option>
          </select>
        </div>
        <button className="w-full border border-cyan-400/30 bg-cyan-400/10 px-4 py-3 text-sm uppercase tracking-[0.18em] text-cyan-200">
          Build workspace
        </button>
      </form>
    </section>
  );
}

function MiniCard({ title, body }: { title: string; body: string }) {
  return (
    <div className="border border-white/10 bg-[#090d14] p-4">
      <h3 className="text-sm font-semibold">{title}</h3>
      <p className="mt-2 text-sm text-slate-400">{body}</p>
    </div>
  );
}

function EmptyState({ label }: { label: string }) {
  return <div className="border border-dashed border-white/10 bg-[#06090f] p-3 text-sm text-slate-500">{label}</div>;
}

function getErrorMessage(caught: unknown) {
  if (caught instanceof Error) return caught.message;
  return "Something went wrong.";
}

function allTasks(board: BoardPayload) {
  return board.milestones.flatMap((group) => group.columns.flatMap((column) => column.tasks));
}

function firstTaskId(board: BoardPayload) {
  return allTasks(board)[0]?.id ?? null;
}

function findTaskById(tasks: TaskNode[], id: number | null): TaskNode | null {
  if (id === null) return null;
  for (const task of tasks) {
    if (task.id === id) return task;
    const child = findTaskById(task.children, id);
    if (child) return child;
  }
  return null;
}

function flattenChecklist(task: TaskNode): TaskNode[] {
  const checklist: TaskNode[] = [];
  for (const child of task.children) {
    if (child.item_type === "checklist") {
      checklist.push(child);
      continue;
    }
    checklist.push(...flattenChecklist(child));
  }
  return checklist;
}

function formatDate(value: string) {
  return new Date(value).toLocaleString([], { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
}
