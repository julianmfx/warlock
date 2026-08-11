import json
import time
import uuid

from warlock.llm import LLMClient
from warlock.supervisor import Supervisor
from warlock.trace_logger import TraceLogger

ROLE = """You are an orchestrator for a multi-agent data and AI platform.
Your job is to decompose a problem into sub-tasks and assign each to the correct specialist domain.

Available domains: {domains}

Return ONLY a JSON array. Each item must have exactly two keys:
- "domain": one of the available domains listed above
- "task": a clear, self-contained instruction for that specialist

No explanation. No markdown. No code fences. No extra keys. Only the JSON array.
"""

MAX_LOOP_ITERATION = 2


class Orchestrator:
    def __init__(
        self, memory, client: LLMClient, model: str, supervisor: Supervisor | None = None
    ):
        self._memory = memory
        self._client = client
        self._model = model
        self._agents = {}
        self._supervisor = supervisor

    def register(self, agent):
        self._agents[agent.name] = agent

    def decompose(self, problem):
        domains = ", ".join(self._agents.keys())
        system = ROLE.format(domains=domains)
        response = self._client.complete(
            model=self._model,
            system=system,
            messages=[{"role": "user", "content": problem}],
        )

        token_spend = self._memory.read("token_spend") or {}
        current_tokens = token_spend.get(
            "orchestrator",
            {"input_tokens": 0, "output_tokens": 0, "cache_read_tokens": 0},
        )
        self._memory.patch(
            "token_spend",
            "orchestrator",
            {
                "input_tokens": current_tokens["input_tokens"]
                + response.usage.input_tokens,
                "output_tokens": current_tokens["output_tokens"]
                + response.usage.output_tokens,
                "cache_read_tokens": current_tokens["cache_read_tokens"]
                + (response.usage.cache_read_tokens or 0),
            },
        )

        text = response.text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1].rsplit("```", 1)[0]
        return json.loads(text)

    def _accept(self, trace_logger, problem, agent_name, task, output, iteration):
        assert self._supervisor is not None
        accepted = self._supervisor.validate(agent_name, task, output)
        trace_logger.log(
            problem=problem,
            agent=agent_name,
            task=task,
            output=output,
            accepted=accepted,
            reason=self._memory.read("validation_results")[agent_name]["reason"],
            iteration=iteration,
        )
        return accepted

    def run(self, problem):
        self._memory.write("problem_statement", problem)
        run_id = str(uuid.uuid4())
        trace_logger = TraceLogger(run_id)
        start = time.time()
        tasks = self.decompose(problem)
        end = time.time()
        elapsed = round(end - start, 2)

        self._memory.patch("timing", "orchestrator", elapsed)
        self._memory.write("task_decomposition", tasks)
        for item in tasks:
            iteration = 0
            agent = self._agents.get(item["domain"])
            if agent:
                start = time.time()
                agent.run(item["task"])
                end = time.time()
                elapsed = round(end - start, 2)
                self._memory.patch("timing", item["domain"], elapsed)

                if self._supervisor:
                    output = self._memory.read("agent_outputs")[item["domain"]]

                    sv_start = time.time()
                    accepted = self._accept(
                        trace_logger,
                        problem,
                        item["domain"],
                        item["task"],
                        output,
                        iteration,
                    )
                    while not accepted and iteration < MAX_LOOP_ITERATION:
                        iteration += 1
                        previous_answer = self._memory.read("agent_outputs")[
                            item["domain"]
                        ]
                        feedback = self._memory.read("validation_results")[
                            item["domain"]
                        ]["reason"]
                        agent.run(item["task"], previous_answer, feedback)
                        output = self._memory.read("agent_outputs")[item["domain"]]
                        accepted = self._accept(
                            trace_logger,
                            problem,
                            item["domain"],
                            item["task"],
                            output,
                            iteration,
                        )

                    if not accepted:
                        self._memory.patch("confidence", item["domain"], "low")
                        self._memory.patch("consensus", item["domain"], "partial")

                    sv_end = time.time()
                    timing = self._memory.read("timing") or {}
                    sv_elapsed = round(
                        timing.get("supervisor", 0) + (sv_end - sv_start), 2
                    )
                    self._memory.patch("timing", "supervisor", sv_elapsed)
