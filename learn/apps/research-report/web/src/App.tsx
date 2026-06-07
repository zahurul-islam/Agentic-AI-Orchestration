import { useEffect, useState } from "react";
import { getHealth, getSkills, runTask, type Health, type RunResult, type Skill } from "./api";

function SkillRow({ skill, active }: { skill: Skill; active: boolean }) {
  return (
    <div
      className={
        "px-3 py-2 rounded-lg border-l-2 " +
        (active ? "border-indigo-600 bg-indigo-50" : "border-transparent hover:bg-slate-50")
      }
    >
      <div className="font-semibold text-sm">{skill.name}</div>
      <div className="text-xs text-slate-500 truncate">{skill.description}</div>
    </div>
  );
}

export default function App() {
  const [health, setHealth] = useState<Health>({ status: "", provider: "…", model: "…" });
  const [skills, setSkills] = useState<Skill[]>([]);
  const [task, setTask] = useState("");
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<RunResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getHealth().then(setHealth).catch(() => {});
    getSkills().then(setSkills).catch(() => {});
  }, []);

  async function run() {
    if (!task.trim() || running) return;
    setRunning(true);
    setError(null);
    try {
      setResult(await runTask(task));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Request failed");
    } finally {
      setRunning(false);
    }
  }

  const badge = result ? result.skill_used ?? "direct answer" : null;

  return (
    <div className="min-h-screen bg-slate-50 text-slate-800">
      <header className="h-16 bg-white border-b border-slate-200 flex items-center px-6 justify-between">
        <div className="flex items-center gap-2">
          <span className="w-3 h-3 rounded-full bg-indigo-600" />
          <span className="font-semibold">Research-to-Report</span>
        </div>
        <div className="text-sm text-slate-500">
          OrchestraKit · provider: {health.provider} · model: {health.model}
        </div>
      </header>

      <div className="flex">
        <aside className="w-72 shrink-0 bg-white border-r border-slate-200 min-h-[calc(100vh-4rem)] p-4">
          <div className="text-xs font-semibold tracking-wide text-slate-400 mb-2">SKILLS</div>
          <div className="space-y-1">
            {skills.map((s) => (
              <SkillRow key={s.name} skill={s} active={badge === s.name} />
            ))}
          </div>
        </aside>

        <main className="flex-1 p-8 max-w-4xl">
          <h1 className="text-lg font-semibold mb-3">What should I research?</h1>
          <div className="flex gap-3 mb-6">
            <input
              className="flex-1 rounded-lg border border-slate-200 px-4 py-2.5 focus:outline-none focus:ring-2 focus:ring-indigo-500 disabled:bg-slate-100"
              placeholder='e.g. "the economics of fusion power"  ·  or "24 * 7 + 3"'
              value={task}
              disabled={running}
              onChange={(e) => setTask(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && run()}
            />
            <button
              onClick={run}
              disabled={running || !task.trim()}
              className="rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white px-6 py-2.5 font-medium"
            >
              {running ? "Running…" : "Run"}
            </button>
          </div>

          <div
            className={
              "rounded-xl shadow-sm border p-5 " +
              (error ? "bg-red-50 border-red-200" : "bg-white border-slate-200")
            }
          >
            <div className="flex items-center justify-between mb-3">
              <h2 className="font-semibold text-slate-700">Result</h2>
              {badge && !error && (
                <span className="text-xs font-medium px-2.5 py-1 rounded-full bg-indigo-50 text-indigo-700">
                  skill: {badge}
                </span>
              )}
            </div>
            {error ? (
              <div className="text-red-600 text-sm">{error}</div>
            ) : result ? (
              <>
                <pre className="whitespace-pre-wrap font-mono text-sm text-slate-800">{result.answer}</pre>
                <div className="mt-4 pt-3 border-t border-slate-100 text-xs text-slate-500 font-mono">
                  tokens: {result.tokens} · cost: ${result.total_cost}
                </div>
              </>
            ) : (
              <div className="text-slate-400 text-sm">Enter a topic above and press Run.</div>
            )}
          </div>
        </main>
      </div>
    </div>
  );
}
