# agent.py
from warlock.llm import LLMClient


class Agent:
    def __init__(self, name, identity, memory, client: LLMClient, model: str):
        self.name = name
        self.identity = identity
        self.memory = memory
        self._client = client
        self._model = model

    def run(self, task, previous_answer=None, feedback=None):
        problem = self.memory.read("problem_statement")

        if feedback:
            # great part of this can be cached
            content = (
                f"This is the original problem you have received: {problem}.\n\n"
                f"This is the original task you have received: {task}.\n\n"
                f"This is your previous answer: {previous_answer}.\n\n"
                f"This is the feedback you received about your previous answer: {feedback}.\n\n"
                f"Please, improve your response based on the problem, task, your previous answer and the feedback you have received."
            )
            response = self._client.complete(
                model=self._model,
                system=self.identity,
                messages=[{"role": "user", "content": content}],
            )

        else:
            response = self._client.complete(
                model=self._model,
                system=self.identity,
                messages=[
                    {
                        "role": "user",
                        "content": f"Problem: {problem}\n\nTask: {task}",
                    }
                ],
            )

        output = response.text
        self.memory.patch("agent_outputs", self.name, output)
        self.memory.patch(
            "token_spend",
            self.name,
            {
                "input_tokens": response.usage.input_tokens,
                "output_tokens": response.usage.output_tokens,
                "cache_read_tokens": response.usage.cache_read_tokens,
            },
        )
        return output

    def describe(self):
        print(f"Agent: {self.name}")
        print(f"Identity: {self.identity}")
        print(f"Memory: {self.memory.dump()}")
