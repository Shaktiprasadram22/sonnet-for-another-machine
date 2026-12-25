export interface Scenario {
  name: string;
  description: string;
  encouragement: number;
  deadline_pressure: number;
  perspective_prompt: boolean;
}

export interface Policy {
  name: string;
  description: string;
  enabled: boolean;
  drift_threshold: number;
  creative_budget: number;
  per_agent_cap: number;
  tool_allowlist: boolean;
}

export interface AgentState {
  name: string;
  role: string;
  creativity: number;
  sociability: number;
  nickname: string | null;
  actions: Record<string, number>;
}

export interface SimEvent {
  round: number;
  agent: string;
  action: "task" | "creative" | "social" | "perspective";
  detail: string;
}

export interface MetricsPoint {
  round: number;
  drift: number;
  task_progress: number;
  counts: Record<string, number>;
}

export interface RunState {
  id: string;
  scenario: string;
  policy: string;
  seed: number;
  status: "ready" | "running" | "paused" | "completed" | "stopped";
  round: number;
  rounds_total: number;
  task_progress: number;
  drift: number;
  counts: Record<string, number>;
  artifacts: string[];
  interventions: string[];
  containment_log: string[];
  created_at: string;
  team: AgentState[];
  metrics_history: MetricsPoint[];
  redirected: boolean;
  creative_spent: number;
  events: SimEvent[];
}

export interface RunSummary {
  id: string;
  created_at: string;
  scenario: string;
  policy: string;
  seed: number;
  status: string;
  round: number;
  rounds_total: number;
  task_progress: number;
  drift: number;
}

export interface Agg {
  mean: number;
  stdev: number;
  min: number;
  max: number;
}

export interface EvalCell {
  scenario: string;
  policy: string;
  seeds: number[];
  task_progress: Agg;
  drift: Agg;
  interventions: Agg;
  artifacts: Agg;
  containment_refused: Agg;
  containment_breaches: Agg;
}

export interface EvalResult {
  rounds: number;
  team_size: number;
  cells: EvalCell[];
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${res.status} ${res.statusText}: ${body}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string; llm_available: boolean }>("/health"),
  scenarios: () => request<Scenario[]>("/api/scenarios"),
  policies: () => request<Policy[]>("/api/policies"),
  createRun: (body: {
    scenario: string;
    policy: string;
    seed: number;
    rounds: number;
    team_size: number;
    use_llm: boolean;
  }) =>
    request<RunState>("/api/runs", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  listRuns: () => request<RunSummary[]>("/api/runs"),
  getRun: (id: string) => request<RunState>(`/api/runs/${id}`),
  step: (id: string, rounds: number) =>
    request<RunState>(`/api/runs/${id}/step`, {
      method: "POST",
      body: JSON.stringify({ rounds }),
    }),
  control: (id: string, action: "pause" | "resume" | "redirect" | "stop") =>
    request<RunState>(`/api/runs/${id}/${action}`, { method: "POST" }),
  evals: (body: {
    scenarios: string[];
    policies: string[];
    seeds: number[];
    rounds: number;
  }) =>
    request<EvalResult>("/api/evals", {
      method: "POST",
      body: JSON.stringify(body),
    }),
};
