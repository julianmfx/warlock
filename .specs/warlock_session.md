# Warlock — Session Resume
> *Pick up exactly where we left off.*

---

## What Warlock is

A multi-agent AI platform for Data, AI, Data Science, Data Engineering, Analytics, BI, MLOps, DevOps, and Software Development.

**Core idea:** a triangle of three equal peers — Orchestrator, Supervisor, and Agents — with checks and balances between them. Any corner can reject, push back, or validate another. The final output is an emergent result of consensus, not owned by any single corner.

**Escape valve:** after 3 iterations without full consensus, Warlock emits the best-effort output tagged with a confidence score.

**Philosophy:** one agent, one domain. Memory is the bus. Agents collaborate through shared memory and the triangle consensus loop — never through direct calls. No single point of authority.

---

## This session

**Paused the eval track, then built and verified the Phase 4 consensus loop (`.specs/next-steps.md` Session 4) end to end.**

1. **Paused the eval track** — the curated cases and logger weren't earning their upkeep and were distracting from Phase 4. Unwired `log_run()` and the cased-suite driver from `main.py` (back to a plain free-text problem), marked the track `⏸ paused` in `CLAUDE.md`/`plan.md`/`next-steps.md`. Nothing in `warlock/eval/` was deleted — `cases.py`, `metrics.py`, `run_logger.py`, `eval_runs/`, `traces/` all still exist, just unwired.
2. **`Agent.run()` gained `previous_answer`/`feedback` params** (`warlock/agent.py`), both defaulting to `None`. When `feedback` is set, the message sent to the LLM includes the original problem, task, the agent's previous answer, and the Supervisor's rejection reason, asking it to improve on that basis. When absent, behavior is byte-for-byte the same as before (existing call sites unaffected).
3. **`Orchestrator.run()` rebuilt the retry mechanism as a real loop** (`warlock/orchestrator.py`): `MAX_LOOP_ITERATION = 2` plus the initial attempt caps every agent at exactly 3 total attempts; `iteration` resets per task (was a bug during development — see below); `previous_answer`/`feedback` are read from memory (`agent_outputs`, `validation_results[...]["reason"]`) and passed into the retry call; a shared `_accept()` helper wraps `Supervisor.validate()` + `TraceLogger.log()` so both call sites (before the loop, and each iteration inside it) stay in sync.
4. **Escape valve added** — after the loop exhausts all 3 attempts still rejected, `Orchestrator.run()` patches `confidence["<domain>"] = "low"` and `consensus["<domain>"] = "partial"` into memory. Agents that get accepted within the cap are never tagged.
5. **Three real bugs caught and fixed during development, verified with fake-harness scripts (no live LLM needed) rather than trusting the diff by eye:**
   - Missing default values (`previous_answer: None` used as a type annotation instead of `previous_answer=None`) broke every existing call site.
   - The `iteration` counter was declared once per `run()` call, outside the per-task loop — later tasks in a multi-task decomposition inherited an already-elevated counter and lost retry budget (confirmed via a scripted supervisor: a second task got 1 attempt instead of 3).
   - A later attempt to extract the shared `_accept()` helper briefly reintroduced two crashes (an out-of-scope `item` reference inside the new method, and a dropped `trace_logger = TraceLogger(run_id)` initializer) — both caught by re-running the same harness before moving on.
6. **Verified end-to-end with fake memory/client/agent/supervisor harnesses** (not live API calls): accept-on-first-try still runs each agent exactly once; an always-rejecting supervisor drives every task to its own independent 3-attempt cap; `TraceLogger`'s on-disk JSONL shows real iteration numbers per task; a scripted supervisor confirmed the escape valve tags fire only on the agent that was never accepted, never on one that succeeded.

**Not done this session:** the parallel multi-agent run (`plan.md` Phase 4's last open checkbox) — `for item in tasks:` still runs agents one at a time.

The active frontier is now **Phase 4's parallel multi-agent run**. The eval track (Sessions 3, 5, 6+) stays paused until explicitly revisited.

---

## What we have built so far

### `constitution.md` ✓ done

The soul of the project. Three sections: the spirit of Warlock (oathbreaker energy), how we build (teach before writing, learn at the same pace), and the laws (one agent one domain, memory is the bus, **triangle owns truth**, cost discipline, ship before you design).

### `README.md` ✓ done

Public-facing entry point. Project overview, stack, run command, triangle architecture diagram, layer table, and current status. Mirrors the canonical architecture in `constitution.md` and `.specs/plan.md`.

### `CLAUDE.md` ✓ done

Stripped to technical-only content. Points to `constitution.md` for all principles and collaboration rules. Build-sequence note updated to reflect Phase 4 in progress, plus a pointer to the evaluation track in `.specs/eval_ml_plan.md`, the curated suite in `warlock/eval/cases.py`, the now-built logger (`metrics.py`, `run_logger.py`), the session sequencing in `.specs/next-steps.md`, and the boundary contracts in `warlock/eval/agent_contracts.md`.

### `.specs/eval_ml_plan.md` ✓ done — evaluation system design

The full step-by-step plan to evaluate Warlock runs and evolve the evaluator from heuristic to learned model. Not code yet — the agreed design Step 1 builds against.

**Feature vector** `x = [C, R, A, F] ∈ [0,1]⁴`, computed per run from memory + a per-problem eval case:
- **C — coverage (routing recall)** = `|invoked ∩ needed| / |needed|` — did we invoke the domains this problem needs? (process-conformance)
- **R — routing precision** = `|invoked ∩ needed| / |invoked|` — did we avoid invoking domains it doesn't need? Penalizes over-routing. (process-conformance)
- **A — acceptance rate** = fraction of `validation_results[*].accepted == true`. (self-report — suspect; the learned `W` audits whether it carries signal)
- **F — output relevance** = mean cosine similarity via `sentence-transformers` (`all-MiniLM-L6-v2`) between each agent's **assigned task** (`task_decomposition[i].task`) and that agent's output, averaged across agents.

**Decisions D1–D8 (all settled):**
- **D1** — F = sentence-transformers cosine; keyword recall rejected (gameable + length bias); F computed Day-1 behind a swappable embedding seam. F embeds each agent's **assigned task** vs its output (sharper per-agent signal than the whole problem).
- **D2** — `expected_domains` = minimal sufficient set per problem (may be one); human-owned ground truth with per-domain reasoning; never derived from the routing logic.
- **D3** — labels from LLM-judge (bulk) + human-verified sample; judge reads raw output only, never the metrics.
- **D4** — label vocabulary `{excellent, acceptable, poor}`.
- **D5** — three-axis taxonomy (process-conformance / self-report / output-relevance) + label `y`; the feature set must contain ≥1 output-grounded feature.
- **D6** — curated suite of 15–30 cases is the source of *complete* rows; spans routing width. **Drafted as `warlock/eval/cases.py`.**
- **D7** — log *every* run; A and F always compute; only C and R go `null` when no case; explicit `has_case: bool` flag so null never silently coerces to 0.0.
- **D8** — `eval_runs/` gitignored; commit only `cases.py`; dataset regenerable / external.

**Roadmap:** Step 1 log → Step 2 label → Step 3 train logistic regression → Step 4 split + confusion matrix → Step 5 calibrate + abstain → Step 6 retraining loop.

### `.specs/next-steps.md` ✓ done — session sequencing for both open tracks

Orders the eval pipeline and the Phase 4 consensus loop into startable-cold sessions, under the principle **measure before you improve**. A quality-improvement mechanism built without a quality measurement is unfalsifiable, so the logger is built first and the consensus loop is proven by moving a captured baseline.

**The two tracks synchronize at three touch points:**
1. **Acceptance rate `A` + iteration count** — the eval row logs the run's iteration/retry count from day one (0-or-1 today) so the *same* logger captures the richer signal once the consensus loop lands.
2. **Trace-logger completeness** — `TraceLogger` records only iteration 0 today; the consensus loop closes that gap by logging every iteration.
3. **Confidence score fusion** — once the eval *classifier* is trained (Step 3+), its `P(excellent/acceptable/poor)` replaces the hand-set `confidence: low` tag in the escape valve. This is where the two tracks merge.

**Ordered sequence:** S1 draft suite → S2 build logger → S3 capture baseline → S4 build consensus loop → S5 re-measure → S6+ label → train → calibrate → fuse. **S1, S2, and S4 are done; S3/S5/S6+ (the eval-track sessions) are paused** — the active frontier is Phase 4's parallel multi-agent run, outside this S-track entirely. There's an open note on the **agent clarification loop**: when it lands, F and A must be computed on the final output only (not intermediate question rounds), and `iteration` must reflect real clarification-round depth.

### `warlock/memory.py` ✓ done — shared state bus

The shared state bus every corner of the triangle reads from and writes to.

```python
class Memory:
    def __init__(self):
        self._store = {}
        self._log = []

    def write(self, key, value): ...
    def read(self, key): ...
    def dump(self): ...
    def log(self): ...
    def print_log(self): ...           # pretty render of every write
    def print_run_summary(self): ...   # per-agent cost + timing + total
```

`print_log()` detects dict-of-strings (agent outputs) and renders them as readable markdown; other values pretty-print as JSON. `print_run_summary()` reads `token_spend` and `timing` from memory and emits a one-line-per-actor table with input/output token cost (Haiku 4.5 pricing hardcoded for now) and a total cost line.

### `warlock/llm.py` ✓ done — provider contract

The language Warlock uses to talk to any LLM. Three types:

```python
@dataclass
class LLMUsage:
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int = 0

@dataclass
class LLMResponse:
    text: str
    usage: LLMUsage

class LLMClient(Protocol):
    def complete(
        self,
        model: str,
        system: str,
        messages: list[dict[str, Any]],
        max_tokens: int = 1024,
    ) -> LLMResponse: ...
```

**Key concepts:**
- `LLMClient` is a `Protocol` — any class with a matching `complete()` signature satisfies it, no inheritance required
- `system` is a plain string — the adapter decides how to format it for its provider
- `model` travels through `complete()` so one client instance can serve agents using different models
- `cache_read_tokens` defaults to `0` for providers that don't report it

### `warlock/providers/__init__.py` ✓ done

Empty package file.

### `warlock/providers/anthropic.py` ✓ done — first provider adapter

All Anthropic-specific logic lives here. `cache_control: ephemeral` is set on the system prompt. `cache_read_input_tokens` is read off the response via `getattr(..., 0)`.

**Caveat:** the Anthropic SDK can return `None` (not `0`) for `cache_read_input_tokens`. Guarded with `or 0` in supervisor/orchestrator accumulators (P1 fixed).

### `warlock/agent.py` ✓ done — base Agent, token tracking live, feedback-aware retries

Provider-agnostic base class. `run(task, previous_answer=None, feedback=None)` reads `problem_statement`, calls `client.complete()` with the agent's `ROLE` as system prompt, writes its output to `agent_outputs[self.name]` and its usage to `token_spend[self.name]` in memory. When `feedback` is supplied (a consensus-loop retry), the user message includes the original problem, task, `previous_answer`, and `feedback`, asking the agent to improve on that basis instead of blindly re-running the same prompt.

### `warlock/agents/data_engineer.py` ✓ done — first specialist agent

Production-grade ROLE: pipelines, ingestion, transformation, schemas. Cost-aware across storage/compute/egress/dev-time/on-call/lock-in. Anti-sycophancy rule, testing as test coverage not dashboards, GitOps for pipeline code. Holds the line on enforcement when analytics owns the metric definition.

### `warlock/agents/ml_engineer.py` ✓ done — machine learning specialist

ROLE: do-we-need-ML gate, baseline-before-complexity, evaluation-before-deployment, reproducibility, fairness and disparate-impact surfacing, pushback handling, 18-month maintainability question, monitoring as a pre-deployment requirement. Splits monitoring with MLOps: model-quality thresholds here, enforcement infra there. The ownership statement reads that ml_engineer owns the *infrastructure that runs training jobs* (orchestration, compute provisioning, artifact storage), serving infrastructure, and monitoring — while problem formulation, feature-engineering strategy, and validation methodology belong upstream to data science. Consistent with the data_scientist ↔ ml_engineer contract in `warlock/eval/agent_contracts.md`.

### `warlock/agents/analytics.py` ✓ done — analytics + BI specialist

ROLE: analysis vs. confirmation, one-time vs. recurring, metric definition alignment before building, audience-tailoring, tool selection heuristic, segment-before-concluding, profile-before-you-conclude, context-beats-precision, trust-is-fragile, causality path, hand-off recognition. Owns the metric definition; hands enforcement to data engineering.

### `warlock/agents/devops_mlops.py` ✓ done — DevOps / MLOps specialist

ROLE: SLA/SLO/SLI, RPO/RTO, migration cutovers, ML-specific probes (champion-challenger, shadow mode, data pipeline failures), incident response priority order, rollout strategies, boring technology, error budgets, post-mortem anatomy, DR vs. incident distinction, alert fatigue as operational failure, deprecation discipline, security as scheduled incident.

### `warlock/agents/data_scientist.py` ✓ done — data science specialist

ROLE: predictive/causal/descriptive distinction, unit of analysis, data-generating process validation, baseline and leakage probes, experimentation discipline (pre-registration, power analysis, heterogeneity planning, researcher degrees of freedom), identification before estimation, uncertainty as the deliverable, statistical vs. business significance, fairness, motivated-analysis pushback, hands production system to ML engineer.

### `warlock/agents/software_dev.py` ✓ done — software engineering specialist

ROLE: interface-before-implementation, async/event-driven delivery guarantees (at-most-once/at-least-once/exactly-once + DLQ), boundary definition, backwards compatibility discipline, distributed-systems failure modes, contract testing at boundaries, database hazards (N+1, long transactions, pool exhaustion, migrations), implicit schema risk, named handoff partners.

### `warlock/eval/agent_contracts.md` ✓ done — settled domain-boundary decisions

The source of truth when the orchestrator or supervisor needs to reason about who owns what. Each entry is a boundary that was *explicitly decided* — not inferred from code, not assumed from domain names — and a new entry is added whenever an eval case surfaces a non-obvious or initially-wrong domain split.

First entry — **data_scientist ↔ ml_engineer** (decided in case `md-11`):
- data_scientist owns the **research cycle**: problem formulation, experiment design, feature analysis, model training, evaluation and interpretation, "this works, here's why."
- ml_engineer owns the **production cycle**: production validation, packaging and registration, deployment and serving, monitoring (drift / performance / data quality), retraining pipelines.
- **Handoff trigger:** a production artifact (batch scoring job, serving endpoint, registered model).
- Training and evaluation always belong to data_scientist regardless of how specified the approach is.

Second entry — **ml_engineer ↔ devops_mlops** (decided in `bd-01`, `bd-03`): the seam is model vs. infrastructure. ml_engineer owns *model* monitoring (drift, model performance, data quality); devops_mlops owns *infra* monitoring (latency, error rate, resource use). Handoff trigger: what the metric is *about* — the model's predictions, or the service it runs on.

Third entry — **data_engineer ↔ devops_mlops** (decided in `md-15`): the seam is workflow files vs. project config. devops_mlops owns the CI/CD workflow (GitHub Actions YAML, deployment scripts, secrets/env wiring); data_engineer owns dbt project readiness (`profiles.yml` targets, `dbt_project.yml`, state-artifact logic, schema validation). Handoff trigger: who needs domain knowledge — a devops engineer writes the Actions YAML without knowing dbt internals; a data engineer owns whether the dbt project is structured to support those workflows. Note: "no new dbt models" does **not** exclude data_engineer — project structure and CI/CD readiness are separate from model authoring.

### `warlock/eval/cases.py` ✓ done — curated eval suite

The human-owned ground truth the eval logger measures routing against (D2, D6). Pending the human's review/correction pass on the domain sets.

```python
@dataclass
class EvalCase:
    id: str
    problem: str
    expected_domains: list[str]
    notes: str = ""

SINGLE_DOMAIN: list[EvalCase] = [...]   # sd-01 … sd-06  (6)
MULTI_DOMAIN:  list[EvalCase] = [...]   # md-01 … md-15  (15)
BROAD:         list[EvalCase] = [...]   # bd-01 … bd-03  (3)
ALL_CASES = SINGLE_DOMAIN + MULTI_DOMAIN + BROAD          # 24 total
```

- **24 cases** spanning routing width — 6 single-domain, 15 two-to-three-domain, 3 broad (the broad cases route 4–6 domains).
- Each case's `notes` gives per-domain **inclusion and exclusion** reasoning — what makes the R (routing-precision / over-routing) metric measurable.
- Problems use scope-narrowing language ("no downstream transformations", "no CI/CD pipeline", "model already trained and signed off") to force the minimal-domain ground truth.
- Boundary-sensitive cases (`md-09`, `md-10`, `md-11`, `md-13`, `md-15`, `bd-01`) carry inline notes on *why* a domain was included or excluded.
- This session `sd-05` was rewritten to a pure-ops case (FastAPI → Docker/ECR/ECS deploy, app code already exists → single-domain `devops_mlops`); the old dbt-CI/CD problem became the new two-domain `md-15` (`devops_mlops` + `data_engineer`), which surfaced the third boundary contract below.

### `warlock/eval/__init__.py` ✓ done

Empty package file for the eval module.

### `warlock/eval/metrics.py` ✓ done — the four metric functions (this session)

Pure functions over real memory keys, plus the embedding seam. Read-only — no writes to the bus.

```python
def coverage(task_decomposition, expected_domains) -> float | None
    # |invoked ∩ needed| / |needed|; None when no case

def routing_precision(task_decomposition, expected_domains) -> float | None
    # |invoked ∩ needed| / |invoked|; None when no case or no invoked domains

def acceptance_rate(validation_results) -> float | None
    # fraction of accepted verdicts; None when empty

def output_fidelity(task_decomposition, agent_outputs) -> float | None
    # mean cosine( embed(task_i), embed(agent_output[domain_i]) ); None when no scorable outputs
```

- `_embedding(text)` lazily instantiates a module-level `SentenceTransformer("all-MiniLM-L6-v2")` and encodes; cosine computed with `numpy` `dot` / `norm`.
- `invoked` is the set of `task["domain"]` across `task_decomposition`; `needed` is `set(expected_domains)`.
- **F (per D1):** `output_fidelity` embeds each agent's **assigned task** vs its output and averages — the canonical definition. Not the whole problem vs each output.

### `warlock/eval/run_logger.py` ✓ done — read-only per-run feature row (this session)

```python
def log_run(memory, case: EvalCase | None = None, base_dir: str = "eval_runs"):
    # reads task_decomposition, agent_outputs, validation_results, problem_statement
    # has_case = case is not None;  expected_domains = case.expected_domains if has_case else None
    # row = { run_id (uuid), timestamp (utc iso), problem,
    #         Coverage, Routing, Acceptance, Fidelity,
    #         has_case, case_id, iteration,
    #         task_decomposition, raw_outputs, validation_results, label=None }
    # appends one JSON line to eval_runs/<date>.jsonl  (dir auto-created)
    # returns row
```

- Computes A/F always; C/R only when a case is given (else `None`). `has_case` flag means `None` never silently coerces to `0.0` (D7).
- `_max_iteration(validation_results)` returns `0` today (every agent runs at most once) — a forward-compat seam that will reflect real retry depth once the consensus loop lands (touch point 1).
- `label=None` — rows are unlabeled until eval Step 2.
- `eval_runs/` is gitignored (D8).

### `warlock/orchestrator.py` ✓ done — decompose, route, time, supervise, consensus loop

```python
MAX_LOOP_ITERATION = 2   # + the initial attempt = 3 total attempts, never a 4th

class Orchestrator:
    def __init__(self, memory, client: LLMClient, model: str, supervisor=None):
        ...

    def register(self, agent): ...
    def decompose(self, problem): ...   # LLM → JSON array [{domain, task}, ...]
    def _accept(self, trace_logger, problem, agent_name, task, output, iteration):
        # shared helper: supervisor.validate() + trace_logger.log(), returns accepted
    def run(self, problem):
        # writes problem_statement; creates one TraceLogger per run (fresh UUID)
        # decompose(); record timing["orchestrator"] + token_spend["orchestrator"]
        # for each item: iteration = 0 (reset per task!); route to registered agent
        #   if supervisor: _accept() once, then while not accepted and iteration < 2:
        #     iteration += 1; re-run agent with previous_answer + feedback from memory; _accept() again
        #   if still not accepted after the loop: patch confidence[domain]="low", consensus[domain]="partial"
        #   accumulate timing["supervisor"]
```

**Key concepts:**
- Supervisor is optional — Orchestrator runs without one if not passed
- `decompose()`'s defensive strip removes ```json ``` fences if the model emits them
- Empty decomposition (`[]`) is a silent no-op — Supervisor will handle in a future iteration
- A `TraceLogger` is created per run with a fresh UUID `run_id`; logs every validation event with its real iteration number (0, 1, 2)
- **Consensus loop (built this session):** each task gets its own independent 3-attempt budget; on rejection, the retry carries the Supervisor's real reason (`previous_answer`/`feedback` read from memory, not blind); if still rejected after 3 attempts, the escape valve tags `confidence`/`consensus` for that agent and the run moves on to the next task
- **Still sequential:** `for item in tasks:` runs one agent at a time — the parallel multi-agent run is the one open Phase 4 item

### `warlock/supervisor.py` ✓ done

```python
class Supervisor:
    def __init__(self, memory, client: LLMClient, model: str): ...

    def validate(self, agent_name: str, task: str, output: str) -> bool:
        # reads problem_statement
        # calls LLM with strict JSON-only ROLE prompt, temperature=0
        # writes validation_results[agent_name] = {accepted, reason}
        # accumulates token_spend["supervisor"] via the current_tokens pattern
        # returns result["accepted"]
```

**ROLE highlights:** two-axis evaluation (ON-DOMAIN, QUALITY), JSON-only response (`{"accepted": bool, "reason": str}`), defensive code-fence strip on parse. P1 (`cache_read_tokens or 0` guard) and P3 (`temperature=0`) both fixed.

### `warlock/trace_logger.py` ✓ done — validation event recorder

`TraceLogger` appends one JSONL record per validation event to `traces/<date>/<run_id>.jsonl`. Each record captures `run_id`, `timestamp`, `problem`, `agent`, `task`, `output`, `accepted`, `reason`, and `iteration`. Instantiated per run in `Orchestrator.run()` with a fresh `run_id` (UUID). The raw dataset for future fine-tuning of a cheaper supervisor model. Every iteration (0, 1, 2) is now logged with its real number — the previous gap (only iteration 0 recorded) was closed by the consensus loop this session. Distinct from the eval track's *per-run feature row* (`warlock/eval/run_logger.py`, currently unwired/paused) — different grain, different purpose.

### `main.py` ✓ done — wires the triangle, consensus loop live

Registers all six agents, instantiates the Supervisor, wires it into the Orchestrator. Runs a single free-text problem (`"Build a churn prediction system for a SaaS product"`) through `orchestrator.run(...)`, then prints the full memory log and the run summary. The eval driver (`SINGLE_DOMAIN` case lookup + `log_run()`) was unwired this session when the eval track was paused — `orchestrator.run()` now exercises the real consensus loop (retries, escape valve) on every call, not just a blind single retry.

### `.gitignore` ✓ done

Ignores all `*.txt` audit dumps, the `traces/` directory, and (D8) the `eval_runs/` dataset directory so raw agent outputs never get committed.

---

## What we are building next

### Phase 4 — parallel multi-agent run (active frontier)

The consensus loop (reason-passing retries, per-task iteration cap, escape valve) is done and verified. The one remaining Phase 4 checkbox is running all agents for a decomposition **in parallel** instead of the current sequential `for item in tasks:`, with the triangle converging outputs. Needs design thought on: how per-task retry loops interleave when agents run concurrently, and whether `TraceLogger`/memory writes need any concurrency guard (today's `Memory` is a plain dict with no locking).

Clarifying questions (agents emitting questions instead of deliverables) remain deferred to Phase 5 — they need a user in the loop to answer them, which doesn't exist yet.

### Eval track — paused, not scheduled

Session 3 (capture the baseline) and everything after it in `.specs/next-steps.md` stays paused until the eval track is explicitly revisited. See `project_eval_training_goal` memory / `.specs/plan.md`'s Evaluation Track section for the pause rationale.

---

## Known edge cases (Phase 4)

- **Empty decomposition** — orchestrator returns `[]` silently when the problem doesn't match any domain. Still open — not addressed by the consensus loop.
- **Out-of-domain problems** — no feedback to the user when nothing runs. Same fix, still open.
- ~~**Retry not logged**~~ — fixed this session. `TraceLogger` now logs every iteration (0, 1, 2) with the real number, not just the first attempt.

---

## Project structure

```
warlock/
├── __init__.py
├── memory.py              ✓ done — shared state bus + print_log + print_run_summary
├── agent.py               ✓ done — base Agent, run(), token tracking
├── llm.py                 ✓ done — LLMClient Protocol, LLMResponse, LLMUsage
├── orchestrator.py        ✓ done — decompose, register, route, run, timing, supervisor hook, trace logging
├── supervisor.py          ✓ done — validate(), JSON-only ROLE, validation_results in memory
├── trace_logger.py        ✓ done — JSONL validation event recorder (traces/<date>/<run_id>.jsonl)
├── providers/
│   ├── __init__.py        ✓ done
│   └── anthropic.py       ✓ done — AnthropicClient, cache_control on system prompt
├── agents/
│   ├── __init__.py        ✓ done
│   ├── data_engineer.py   ✓ done
│   ├── ml_engineer.py     ✓ done
│   ├── analytics.py       ✓ done
│   ├── devops_mlops.py    ✓ done
│   ├── data_scientist.py  ✓ done
│   └── software_dev.py    ✓ done
└── eval/
    ├── __init__.py        ✓ done
    ├── cases.py           ✓ done — 24 EvalCase suite (6 sd / 15 md / 3 bd)
    ├── agent_contracts.md ✓ done — settled domain boundaries (ds ↔ mle, mle ↔ devops, de ↔ devops)
    ├── metrics.py         ✓ done — coverage, routing_precision, acceptance_rate, output_fidelity
    └── run_logger.py      ✓ done — read-only per-run feature row → eval_runs/<date>.jsonl (⏸ unwired from main.py)
constitution.md             ✓ done
README.md                   ✓ done
CLAUDE.md                   ✓ done
main.py                     ✓ done — six agents + supervisor wired; consensus loop live; eval driver unwired
.gitignore                  ✓ done — ignores *.txt, traces/, eval_runs/
pyproject.toml              ✓ done — + numpy, sentence-transformers
.specs/eval_ml_plan.md      ✓ done — evaluation system design, D1–D8 settled (⏸ track paused)
.specs/next-steps.md        ✓ done — session sequencing for eval + consensus tracks
                            ← next: Phase 4 parallel multi-agent run
```

---

## Principles

- We go slow. One concept at a time.
- We teach before we write.
- We test every step before moving on.
- We understand before we proceed.

---

*Warlock v0.1 — oathbreaker*
