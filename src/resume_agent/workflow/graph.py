"""The only module that knows LangGraph."""
from langgraph.graph import END, START, StateGraph

from resume_agent.model.validation import ValidationReport
from resume_agent.workflow.steps import ResumeState, ResumeSteps


class ResumeWorkflow:
    def __init__(self, steps: ResumeSteps):
        graph = StateGraph(ResumeState)
        graph.add_node("parse", steps.parse)
        graph.add_node("validate", steps.validate)
        graph.add_node("review", steps.review)
        graph.add_node("score", steps.score)
        graph.add_edge(START, "parse")
        graph.add_edge("parse", "validate")
        graph.add_conditional_edges("validate", lambda state: "review" if steps.needs_review(state) else END,
                                    ["review", END])
        graph.add_edge("review", "score")
        graph.add_edge("score", END)
        self._graph = graph.compile()

    def run(self, path: str) -> ValidationReport:
        return self.run_state(path)["report"]

    def run_state(self, path: str) -> ResumeState:
        """Everything the run produced: the parsed resume (``raw``) and the ``report``."""
        return self._graph.invoke({"path": str(path)})
