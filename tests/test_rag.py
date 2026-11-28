from pathlib import Path
from rag import retrieve
from workflow import combine_node


def test_rag_returns_rubric_for_scoring_query():
    results = retrieve("rubric scoring proposal problem clarity deliverables", 5)
    assert results
    assert any("rubric" in item["source"] for item in results)
    assert all("section" in item and "score" in item for item in results)


def test_conflict_proposal_triggers_escalation_and_revised_proposal():
    conflict_text = (Path(__file__).resolve().parent.parent / "documents" / "sample_conflict_proposal.txt").read_text(encoding="utf-8")
    hits = retrieve(conflict_text, 5)
    out = combine_node({
        "proposal": conflict_text,
        "citations": hits,
        "agent_reviews": {
            "analyst": "Score: 2.5/5. Missing measurable outcomes.",
            "budget": "Budget INR 107,000 exceeds INR 15,000 cap (resources.md | Resource Limits (Demo)).",
            "technical": "Verdict: escalation required. Unsupported aviation/safety claims; score 1.5/5.",
        },
    })
    assert out["constraint_status"] == "Flagged"
    assert "Mentor review required" in out["verdict"]
    assert any("107,000" in c for c in out["conflicts"])
    assert "Budget:" in out["revised_proposal"]
    assert "Team Size:" in out["revised_proposal"]
    assert "Timeline:" in out["revised_proposal"]
