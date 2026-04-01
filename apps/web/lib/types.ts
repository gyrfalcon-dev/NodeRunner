export type NodeStatus = "locked" | "available" | "in_progress" | "completed";
export type BoardStatus = "todo" | "in_progress" | "done";
export type NodeType = "objective" | "subobjective" | "checklist";

export interface Project {
  id: number;
  title: string;
  summary: string | null;
  created_at: string;
  updated_at: string;
}

export interface Milestone {
  id: number;
  project_id: number;
  title: string;
  sort_order: number;
}

export interface TaskNode {
  id: number;
  project_id: number;
  milestone_id: number | null;
  parent_id: number | null;
  item_type: NodeType;
  title: string;
  phase_label: string | null;
  sort_order: number;
  description: string | null;
  estimate_minutes: number;
  difficulty_score: number;
  progress_percent: number;
  progress_note: string | null;
  last_progress_at: string | null;
  last_touched_at: string | null;
  status: NodeStatus;
  board_status: BoardStatus;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
  children: TaskNode[];
}

export interface TaskEdge {
  id: number;
  project_id: number;
  source_node_id: number;
  target_node_id: number;
}

export interface GraphPayload {
  project: Project;
  nodes: TaskNode[];
  edges: TaskEdge[];
}

export interface PhaseGroup {
  title: string;
  summary: string;
  tasks: TaskNode[];
}

export interface RoadmapPayload {
  project: Project;
  project_summary: string;
  recommended_next_step: string;
  explanation: string;
  phases: PhaseGroup[];
  available_tasks: TaskNode[];
}

export interface BoardColumn {
  title: "To Do" | "In Progress" | "Done";
  key: BoardStatus;
  tasks: TaskNode[];
}

export interface MilestoneBoardGroup {
  milestone: Milestone;
  columns: BoardColumn[];
  completion_percent: number;
  momentum_label: string;
}

export interface BoardPayload {
  project: Project;
  milestones: MilestoneBoardGroup[];
  highlighted_task_id: number | null;
}

export interface OutlineMilestoneGroup {
  milestone: Milestone;
  root_items: TaskNode[];
  completion_percent: number;
}

export interface OutlinePayload {
  project: Project;
  milestones: OutlineMilestoneGroup[];
}

export interface JourneyMilestone {
  id: number | null;
  title: string;
  total_tasks: number;
  completed_tasks: number;
  completion_percent: number;
  momentum_label: string;
}

export interface JourneyPayload {
  project: Project;
  summary: string;
  completion_percent: number;
  current_focus: string;
  streak_message: string;
  milestones: JourneyMilestone[];
  active_progress_count: number;
  boss_objectives: string[];
  project_health: string[];
}

export interface JournalEntry {
  title: string;
  detail: string;
  created_at: string;
}

export interface JournalPayload {
  project: Project;
  recap: string;
  entries: JournalEntry[];
}

export interface Bounty {
  id: number;
  title: string;
  description: string;
  target_count: number;
  current_count: number;
  multiplier: number;
  status: "active" | "completed" | "expired";
  expires_at: string | null;
}

export interface UserState {
  level: number;
  xp: number;
  xp_to_next_level: number;
  heat: number;
  heat_state: "stable" | "warm" | "critical";
  active_bounty: Bounty | null;
}

export interface CompletionResponse {
  node: TaskNode;
  newly_unlocked_node_ids: number[];
  user_state: UserState;
  prompt_message: string;
}

export interface ArchiveResponse {
  project_id: number;
  completed_nodes: TaskNode[];
}

export interface CommandResponse {
  parsed_command: {
    action: "create_node" | "complete_node" | "noop";
    title: string | null;
    estimate_minutes: number | null;
    difficulty_score: number | null;
    node_id: number | null;
  };
  applied: boolean;
  message: string;
  created_node: TaskNode | null;
  user_state: UserState | null;
}

export interface PlannerResponse {
  project: Project;
  project_summary: string;
  explanation: string;
  recommended_next_step: string;
  phases: PhaseGroup[];
}
