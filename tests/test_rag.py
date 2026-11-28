from rag import retrieve

def test_rag_returns_rubric_for_scoring_query():
    results=retrieve("rubric scoring proposal problem clarity deliverables",5)
    assert results
    assert any("rubric" in item["source"] for item in results)
