from services.agent.graph import SimpleDocAgent


class FakeLLM:
    def __init__(self):
        self.grades, self.refinements = [False, True], 0

    def embed(self, text):
        return [0.1, 0.2]

    def rerank(self, query, documents):
        return [(index, 1.0 - index / 10) for index in range(len(documents))]

    def json_decision(self, **kwargs):
        return {"relevant": self.grades.pop(0)}

    def chat(self, *, system, user):
        if "Rewrite a retrieval query" in system:
            self.refinements += 1
            return "revised contract question"
        return "The quote is complete. [doc-1]"


class FakeVectors:
    def __init__(self):
        self.workspaces = []

    def search(self, *, workspace_id, query_vector, limit=12):
        self.workspaces.append(workspace_id)
        return [{"payload": {"tenant_id": workspace_id, "document_id": "doc-1", "chunk_index": 0, "text": "The quote is complete."}}]

    def filter_documents(self, **kwargs):
        return []


def test_agent_self_corrects_once_and_never_changes_workspace_scope():
    llm, vectors = FakeLLM(), FakeVectors()
    result = SimpleDocAgent(llm, vectors).invoke(workspace_id="workspace-a", question="Is my quote complete?")
    assert result["answer"] == "The quote is complete. [doc-1]"
    assert result["correction_attempt"] == 1
    assert llm.refinements == 1
    assert vectors.workspaces == ["workspace-a", "workspace-a"]
