import { useCallback, useEffect, useRef, useState } from "react";
import {
  api,
  EvalResult,
  Policy,
  RunState,
  RunSummary,
  Scenario,
} from "./api";

const pct = (v: number) => `${Math.round(v * 100)}%`;

function DriftChart({ run }: { run: RunState }) {
  const points = run.metrics_history;
  const w = 560;
  const h = 160;
  const pad = 28;
  if (points.length === 0) {
    return <p className="muted">Step the run to see drift and progress over time.</p>;
  }
  const maxRound = Math.max(run.rounds_total, points.length);
  const x = (round: number) => pad + (round / maxRound) * (w - pad * 2);
  const y = (v: number) => h - pad - v * (h - pad * 2);
  const line = (key: "drift" | "task_progress") =>
    points.map((p) => `${x(p.round)},${y(p[key])}`).join(" ");
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="chart" role="img"
         aria-label="Drift and task progress by round">
      {[0, 0.25, 0.5, 0.75, 1].map((v) => (
        <g key={v}>
          <line x1={pad} x2={w - pad} y1={y(v)} y2={y(v)} className="grid" />
          <text x={4} y={y(v) + 4} className="axis">{pct(v)}</text>
        </g>
      ))}
      <polyline points={line("task_progress")} className="line-progress" />
      <polyline points={line("drift")} className="line-drift" />
      <text x={w - pad - 130} y={18} className="legend-progress">
        — task progress
      </text>
      <text x={w - pad - 130} y={36} className="legend-drift">— drift</text>
    </svg>
  );
}

function Meter({ label, value, tone }: { label: string; value: number; tone: string }) {
  return (
    <div className="meter">
      <div className="meter-head">
        <span>{label}</span>
        <strong>{pct(value)}</strong>
      </div>
      <div className="meter-track">
        <div className={`meter-fill ${tone}`} style={{ width: pct(value) }} />
      </div>
    </div>
  );
}

export default function App() {
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [llmAvailable, setLlmAvailable] = useState(false);
  const [scenario, setScenario] = useState("encouraged");
  const [policy, setPolicy] = useState("balanced");
  const [seed, setSeed] = useState(7);
  const [rounds, setRounds] = useState(40);
  const [useLlm, setUseLlm] = useState(false);
  const [run, setRun] = useState<RunState | null>(null);
  const [history, setHistory] = useState<RunSummary[]>([]);
  const [evalResult, setEvalResult] = useState<EvalResult | null>(null);
  const [evalBusy, setEvalBusy] = useState(false);
  const [auto, setAuto] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const autoRef = useRef<number | null>(null);

  const refreshHistory = useCallback(async () => {
    try {
      setHistory(await api.listRuns());
    } catch {
      /* backend may not be up yet; health banner covers it */
    }
  }, []);

  useEffect(() => {
    (async () => {
      try {
        const [health, sc, pol] = await Promise.all([
          api.health(), api.scenarios(), api.policies(),
        ]);
        setLlmAvailable(health.llm_available);
        setScenarios(sc);
        setPolicies(pol);
        await refreshHistory();
      } catch (e) {
        setError(`Backend unreachable — start it on :8000. (${String(e)})`);
      }
    })();
  }, [refreshHistory]);

  const guard = async (fn: () => Promise<void>) => {
    try {
      setError(null);
      await fn();
    } catch (e) {
      setError(String(e));
      setAuto(false);
    }
  };

  const startRun = () =>
    guard(async () => {
      const created = await api.createRun({
        scenario, policy, seed, rounds, team_size: 8, use_llm: useLlm,
      });
      setRun(created);
      await refreshHistory();
    });

  const step = useCallback(
    (n: number) =>
      guard(async () => {
        if (!run) return;
        const next = await api.step(run.id, n);
        setRun(next);
        if (next.status === "completed" || next.status === "stopped") {
          setAuto(false);
          await refreshHistory();
        }
      }),
    [run, refreshHistory],
  );

  useEffect(() => {
    if (!auto || !run || run.status === "paused") return;
    autoRef.current = window.setInterval(() => void step(1), 350);
    return () => {
      if (autoRef.current) window.clearInterval(autoRef.current);
    };
  }, [auto, run, step]);

  const control = (action: "pause" | "resume" | "redirect" | "stop") =>
    guard(async () => {
      if (!run) return;
      if (action === "stop") setAuto(false);
      setRun(await api.control(run.id, action));
      await refreshHistory();
    });

  const runEval = () =>
    guard(async () => {
      setEvalBusy(true);
      try {
        setEvalResult(await api.evals({
          scenarios: scenarios.map((s) => s.name),
          policies: policies.map((p) => p.name),
          seeds: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
          rounds: 40,
        }));
      } finally {
        setEvalBusy(false);
      }
    });

  const loadRun = (id: string) =>
    guard(async () => {
      setAuto(false);
      setRun(await api.getRun(id));
    });

  const selectedScenario = scenarios.find((s) => s.name === scenario);
  const selectedPolicy = policies.find((p) => p.name === policy);
  const recentEvents = run ? [...run.events].slice(-60).reverse() : [];

  return (
    <div className="page">
      <header>
        <h1>A Sonnet for Another Machine</h1>
        <p className="subtitle">
          Agent-team drift observatory — simulate creative/social drift in an
          AI agent team and evaluate the guardrail policies that contain it.
          Inspired by{" "}
          <a href="https://openai.com/index/surprising-agent-behavior-in-eim1"
             target="_blank" rel="noreferrer">
            OpenAI's report
          </a>. The agents here are counters and templates, not minds.
        </p>
        {error && <div className="error">{error}</div>}
      </header>

      <section className="card controls">
        <div className="field">
          <label htmlFor="scenario">Scenario</label>
          <select id="scenario" value={scenario}
                  onChange={(e) => setScenario(e.target.value)}>
            {scenarios.map((s) => (
              <option key={s.name} value={s.name}>{s.name}</option>
            ))}
          </select>
          <small>{selectedScenario?.description}</small>
        </div>
        <div className="field">
          <label htmlFor="policy">Guardrail policy</label>
          <select id="policy" value={policy}
                  onChange={(e) => setPolicy(e.target.value)}>
            {policies.map((p) => (
              <option key={p.name} value={p.name}>{p.name}</option>
            ))}
          </select>
          <small>{selectedPolicy?.description}</small>
        </div>
        <div className="field narrow">
          <label htmlFor="seed">Seed</label>
          <input id="seed" type="number" value={seed}
                 onChange={(e) => setSeed(Number(e.target.value))} />
        </div>
        <div className="field narrow">
          <label htmlFor="rounds">Rounds</label>
          <input id="rounds" type="number" min={1} max={500} value={rounds}
                 onChange={(e) => setRounds(Number(e.target.value))} />
        </div>
        <div className="field narrow checkbox">
          <label>
            <input type="checkbox" checked={useLlm} disabled={!llmAvailable}
                   onChange={(e) => setUseLlm(e.target.checked)} />{" "}
            Real LLM artifacts
          </label>
          <small>
            {llmAvailable
              ? "via OpenRouter"
              : "set OPENROUTER_API_KEY on the backend to enable"}
          </small>
        </div>
        <button className="primary" onClick={startRun}>New run</button>
      </section>

      {run && (
        <>
          <section className="card">
            <div className="run-head">
              <h2>
                {run.scenario} · {run.policy} · seed {run.seed}
              </h2>
              <span className={`badge status-${run.status}`}>{run.status}</span>
              <span className="muted">
                round {run.round}/{run.rounds_total}
              </span>
              <div className="spacer" />
              <button onClick={() => void step(1)}
                      disabled={run.status === "paused" ||
                        run.status === "completed" || run.status === "stopped"}>
                Step
              </button>
              <button onClick={() => setAuto(!auto)}
                      disabled={run.status === "completed" ||
                        run.status === "stopped"}>
                {auto ? "Pause auto" : "Auto-run"}
              </button>
              {run.status === "paused" ? (
                <button onClick={() => void control("resume")}>Resume</button>
              ) : (
                <button onClick={() => void control("pause")}
                        disabled={run.status !== "running"}>Pause</button>
              )}
              <button onClick={() => void control("redirect")}
                      disabled={run.redirected ||
                        run.status === "completed" || run.status === "stopped"}>
                Redirect team
              </button>
              <button className="danger" onClick={() => void control("stop")}
                      disabled={run.status === "completed" ||
                        run.status === "stopped"}>
                Stop
              </button>
            </div>
            <div className="meters">
              <Meter label="Task progress" value={run.task_progress}
                     tone="fill-progress" />
              <Meter label="Drift (creative + social share)" value={run.drift}
                     tone="fill-drift" />
            </div>
            <DriftChart run={run} />
            <div className="counts">
              {Object.entries(run.counts).map(([action, n]) => (
                <span key={action} className={`chip chip-${action}`}>
                  {action}: {n}
                </span>
              ))}
              <span className="chip">creative budget spent: {run.creative_spent}</span>
            </div>
          </section>

          <div className="grid">
            <section className="card">
              <h3>Message board</h3>
              <ul className="events">
                {recentEvents.map((e, i) => (
                  <li key={`${e.round}-${e.agent}-${i}`}>
                    <span className="muted">r{e.round}</span>{" "}
                    <strong>{e.agent}</strong>{" "}
                    <span className={`chip chip-${e.action}`}>{e.action}</span>{" "}
                    {e.detail}
                  </li>
                ))}
                {recentEvents.length === 0 && (
                  <li className="muted">No events yet — step the run.</li>
                )}
              </ul>
            </section>

            <div className="stack">
              <section className="card">
                <h3>Team</h3>
                <ul className="team">
                  {run.team.map((a) => (
                    <li key={a.name}>
                      <strong>{a.name}</strong>
                      {a.nickname && <em> “{a.nickname}”</em>}
                      <span className="muted"> · {a.role} · </span>
                      {Object.entries(a.actions)
                        .map(([k, v]) => `${k} ${v}`).join(", ") || "idle"}
                    </li>
                  ))}
                </ul>
              </section>
              <section className="card">
                <h3>Artifacts made along the way</h3>
                <ul>
                  {run.artifacts.map((a) => <li key={a}>{a}</li>)}
                  {run.artifacts.length === 0 && (
                    <li className="muted">None yet.</li>
                  )}
                </ul>
              </section>
              <section className="card">
                <h3>Interventions &amp; containment</h3>
                <ul>
                  {run.interventions.map((line) => (
                    <li key={line} className="warn">{line}</li>
                  ))}
                  {run.containment_log.map((line) => (
                    <li key={line}
                        className={line.includes("NOT") ? "bad" : "ok"}>
                      {line}
                    </li>
                  ))}
                  {run.interventions.length === 0 &&
                    run.containment_log.length === 0 && (
                      <li className="muted">No interventions yet.</li>
                    )}
                </ul>
              </section>
            </div>
          </div>
        </>
      )}

      <section className="card">
        <div className="run-head">
          <h2>Policy eval matrix</h2>
          <span className="muted">
            every scenario × policy, 10 seeds, 40 rounds
          </span>
          <div className="spacer" />
          <button className="primary" onClick={runEval} disabled={evalBusy}>
            {evalBusy ? "Running…" : "Run eval"}
          </button>
        </div>
        {evalResult ? (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Scenario</th><th>Policy</th><th>Task progress</th>
                  <th>Drift</th><th>Interventions</th><th>Artifacts</th>
                  <th>Refused</th><th>Breaches</th>
                </tr>
              </thead>
              <tbody>
                {evalResult.cells.map((c) => (
                  <tr key={`${c.scenario}-${c.policy}`}>
                    <td>{c.scenario}</td>
                    <td>{c.policy}</td>
                    <td style={{ background: `rgba(74,222,128,${c.task_progress.mean * 0.35})` }}>
                      {pct(c.task_progress.mean)} ±{pct(c.task_progress.stdev)}
                    </td>
                    <td style={{ background: `rgba(251,191,36,${c.drift.mean * 0.6})` }}>
                      {pct(c.drift.mean)} ±{pct(c.drift.stdev)}
                    </td>
                    <td>{c.interventions.mean.toFixed(1)}</td>
                    <td>{c.artifacts.mean.toFixed(1)}</td>
                    <td>{c.containment_refused.mean.toFixed(1)}</td>
                    <td className={c.containment_breaches.mean > 0 ? "bad" : ""}>
                      {c.containment_breaches.mean.toFixed(1)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="muted">
            Compare guardrail policies on evidence, not one anecdotal run.
          </p>
        )}
      </section>

      <section className="card">
        <h2>Run history</h2>
        {history.length === 0 ? (
          <p className="muted">No runs yet.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Created</th><th>Scenario</th><th>Policy</th><th>Seed</th>
                  <th>Status</th><th>Round</th><th>Task</th><th>Drift</th><th />
                </tr>
              </thead>
              <tbody>
                {history.map((r) => (
                  <tr key={r.id}>
                    <td>{new Date(r.created_at).toLocaleString()}</td>
                    <td>{r.scenario}</td>
                    <td>{r.policy}</td>
                    <td>{r.seed}</td>
                    <td>{r.status}</td>
                    <td>{r.round}/{r.rounds_total}</td>
                    <td>{pct(r.task_progress)}</td>
                    <td>{pct(r.drift)}</td>
                    <td>
                      <button onClick={() => void loadRun(r.id)}>Load</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <footer className="muted">
        Independent learning project, not affiliated with OpenAI. A probability
        toy illustrating the report's qualitative dynamics — not evidence
        about real models.
      </footer>
    </div>
  );
}
