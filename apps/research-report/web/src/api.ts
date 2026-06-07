// Typed client for the Research-to-Report backend (mirrors apps/research-report/server/app.py).

export interface Health {
  status: string;
  provider: string;
  model: string;
}
export interface Skill {
  name: string;
  description: string;
}
export interface RunResult {
  answer: string;
  skill_used: string | null;
  routed_to: string | null;
  tokens: number;
  total_cost: number;
}

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init);
  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(typeof body.detail === "string" ? body.detail : "Request failed");
  }
  return res.json() as Promise<T>;
}

export const getHealth = () => json<Health>("/api/health");
export const getSkills = () => json<Skill[]>("/api/skills");
export const runTask = (task: string) =>
  json<RunResult>("/api/run", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ task }),
  });
