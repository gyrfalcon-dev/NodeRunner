import type {
  ArchiveResponse,
  BoardPayload,
  BoardStatus,
  CommandResponse,
  CompletionResponse,
  GraphPayload,
  JournalPayload,
  JourneyPayload,
  Milestone,
  NodeType,
  PlannerResponse,
  Project,
  OutlinePayload,
  RoadmapPayload,
  TaskNode,
  UserState,
} from "./types";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";
const DEV_USER_ID = process.env.NEXT_PUBLIC_DEV_USER_ID || "dev-user";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      "x-user-id": DEV_USER_ID,
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Request failed for ${path}`);
  }

  return response.json() as Promise<T>;
}

export const api = {
  getProjects(): Promise<Project[]> {
    return request<Project[]>("/projects");
  },
  createProject(title: string, summary?: string): Promise<Project> {
    return request<Project>("/projects", {
      method: "POST",
      body: JSON.stringify({ title, summary }),
    });
  },
  createMilestone(projectId: number, title: string, sortOrder = 0): Promise<Milestone> {
    return request<Milestone>("/milestones", {
      method: "POST",
      body: JSON.stringify({ project_id: projectId, title, sort_order: sortOrder }),
    });
  },
  generatePlan(goal: string, deadline?: string, weeklyHours?: number, priority: "low" | "medium" | "high" = "medium"): Promise<PlannerResponse> {
    return request<PlannerResponse>("/planner/generate", {
      method: "POST",
      body: JSON.stringify({ goal, deadline, weekly_hours: weeklyHours, priority }),
    });
  },
  getRoadmap(projectId: number): Promise<RoadmapPayload> {
    return request<RoadmapPayload>(`/projects/${projectId}/roadmap`);
  },
  getBoard(projectId: number): Promise<BoardPayload> {
    return request<BoardPayload>(`/projects/${projectId}/board`);
  },
  getOutline(projectId: number): Promise<OutlinePayload> {
    return request<OutlinePayload>(`/projects/${projectId}/outline`);
  },
  getJourney(projectId: number): Promise<JourneyPayload> {
    return request<JourneyPayload>(`/projects/${projectId}/journey`);
  },
  getJournal(projectId: number): Promise<JournalPayload> {
    return request<JournalPayload>(`/projects/${projectId}/journal`);
  },
  getGraph(projectId: number): Promise<GraphPayload> {
    return request<GraphPayload>(`/projects/${projectId}/graph`);
  },
  createNode(
    projectId: number,
    title: string,
    options?: {
      estimateMinutes?: number;
      difficultyScore?: number;
      milestoneId?: number | null;
      parentId?: number | null;
      itemType?: NodeType;
      phaseLabel?: string;
      sortOrder?: number;
      description?: string;
    },
  ): Promise<TaskNode> {
    return request<TaskNode>("/nodes", {
      method: "POST",
      body: JSON.stringify({
        project_id: projectId,
        milestone_id: options?.milestoneId,
        parent_id: options?.parentId,
        item_type: options?.itemType ?? "objective",
        title,
        phase_label: options?.phaseLabel,
        sort_order: options?.sortOrder ?? 0,
        description: options?.description,
        estimate_minutes: options?.estimateMinutes ?? 30,
        difficulty_score: options?.difficultyScore ?? 1,
      }),
    });
  },
  updateNode(
    nodeId: number,
    payload: {
      title?: string;
      description?: string;
      milestone_id?: number | null;
      parent_id?: number | null;
      board_status?: BoardStatus;
    },
  ): Promise<TaskNode> {
    return request<TaskNode>(`/nodes/${nodeId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  completeNode(nodeId: number): Promise<CompletionResponse> {
    return request<CompletionResponse>(`/nodes/${nodeId}/complete`, {
      method: "POST",
    });
  },
  moveNode(nodeId: number, boardStatus: BoardStatus): Promise<TaskNode> {
    return request<TaskNode>(`/nodes/${nodeId}/move`, {
      method: "POST",
      body: JSON.stringify({ board_status: boardStatus }),
    });
  },
  updateTaskProgress(nodeId: number, progressPercent: number, progressNote?: string): Promise<TaskNode> {
    return request<TaskNode>(`/nodes/${nodeId}/progress`, {
      method: "POST",
      body: JSON.stringify({ progress_percent: progressPercent, progress_note: progressNote }),
    });
  },
  getUserState(): Promise<UserState> {
    return request<UserState>("/me/state");
  },
  takeBreak(): Promise<{ user_state: UserState; prompt_message: string }> {
    return request<{ user_state: UserState; prompt_message: string }>("/me/break", {
      method: "POST",
    });
  },
  getArchive(projectId: number): Promise<ArchiveResponse> {
    return request<ArchiveResponse>(`/projects/${projectId}/archive`);
  },
  sendCommand(projectId: number, input: string): Promise<CommandResponse> {
    return request<CommandResponse>("/terminal/command", {
      method: "POST",
      body: JSON.stringify({ project_id: projectId, input }),
    });
  },
};
