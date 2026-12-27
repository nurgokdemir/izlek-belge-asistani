"""HTTP fixture only. Exercise the real extraction, index, scope and citation checks."""
import re


class FakeOllama:
    model = "fixture-chat"
    embedding = "fixture-embed"

    def __init__(self, answers=None):
        self.answers = answers or {}
        self.batches = []
        self.prompts = []

    def status(self):
        return dict(ready=True, model=self.model, embedding=self.embedding, message="Test")

    def embed(self, texts):
        self.batches.append(list(texts))
        return [[1., 0.] for _ in texts]

    def generate(self, system, prompt, schema):
        self.prompts.append(prompt)
        # Supply a controlled reply only when the selected document actually
        # contributed the fixture's evidence to the numbered model input.
        rows = re.findall(r"^(\d+)\. (.+)$", prompt, flags=re.MULTILINE)
        if len(rows) == 1 and re.fullmatch(r"[0-9]", rows[0][1]):
            return {"lines": [1], "answer": rows[0][1]}
        for question, value in self.answers.items():
            if question in prompt:
                for number, row in rows:
                    if value in row:
                        return {"lines": [int(number)], "answer": row}
        return {"lines": [], "answer": ""}
