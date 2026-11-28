from typing import TypedDict
from langgraph.graph import StateGraph, END
from rag import retrieve
from agents import run_crew_reviews
from config import settings
import requests, json, re

class EvalState(TypedDict, total=False):
    proposal:str
    evidence:str
    citations:list
    agent_reviews:dict
    conflicts:list
    combined_review:str
    revised_proposal:str
    verdict:str
    average_score:float
    constraint_status:str
    agreement:str
    errors:list

def retrieval_node(state):
    hits=retrieve(state["proposal"],5)
    evidence="\n\n".join(f"[{h['source']} | {h['section']}] {h['text']}" for h in hits)
    citations=[{"source":h["source"],"section":h["section"],"score":round(h["score"],3),"text":h["text"]} for h in hits]
    return {"evidence":evidence,"citations":citations}

def crew_node(state):
    reviews=run_crew_reviews(state["proposal"],state.get("evidence",""))
    return {"agent_reviews":{"analyst":reviews["analyst"],"budget":reviews["budget"]}}

def a2a_node(state):
    payload={"jsonrpc":"2.0","id":"projecteval-technical-review","method":"message/send",
             "params":{"message":{"role":"user","parts":[{"type":"text","text":json.dumps({
                 "proposal":state["proposal"],
                 "evidence":state.get("evidence",""),
                 "prior_reviews":state.get("agent_reviews",{})})}]}}}
    response=requests.post(settings.a2a_url.rstrip("/")+"/rpc",json=payload,timeout=90)
    response.raise_for_status()
    data=response.json()
    if "error" in data: raise RuntimeError(data["error"].get("message","A2A specialist error"))
    report=data["result"]["message"]["parts"][0]["text"]
    reviews=dict(state.get("agent_reviews",{})); reviews["technical"]=report
    return {"agent_reviews":reviews}

def combine_node(state):
    reviews=state.get("agent_reviews",{})
    analyst=reviews.get("analyst",""); budget=reviews.get("budget",""); tech=reviews.get("technical","")
    conflicts=[]
    all_text=(analyst+"\n"+budget+"\n"+tech).lower()
    # Deterministic policy checks are intentionally independent of model opinion.
    proposal=state["proposal"].lower()
    budget_matches=re.findall(r"(?:inr|rs\.?|₹)\s*([\d,]+)",proposal)
    max_budget=max((int(m.replace(",","")) for m in budget_matches),default=0)
    if max_budget>15000:
        conflicts.append(f"Budget constraint violation: stated INR {max_budget:,} exceeds the INR 15,000 demo cap.")
    if not any(term in proposal for term in ["team of","team size","members"]):
        conflicts.append("Team size is not clearly stated; verify the 2–4 student guideline.")
    if not any(term in proposal for term in ["week","weeks","month","months"]):
        conflicts.append("Project duration is missing; verify the 8–12 week guideline.")
    if not state.get("citations"):
        conflicts.append("RAG found no relevant supporting passages. Human review is required.")
    if "violation" in all_text or "exceeds" in all_text or "constraint" in all_text:
        conflicts.append("One or more agent reviews flagged a possible resource or policy constraint; inspect the individual reports.")
    if "needs improvement" in tech.lower() or "not feasible" in tech.lower() or "escalation required" in tech.lower() or "unsupported" in tech.lower():
        conflicts.append("Review Agent / Technical Reviewer identified feasibility concerns or escalated an unsupported claim.")
    # Model scores are not parsed as authoritative; policy verdict is conservatively human-gated.
    avg=0.0
    scores=re.findall(r"(?:score|rating)[^\d]{0,20}([0-5](?:\.\d)?)\s*/?\s*5",analyst+" "+tech,re.I)
    if scores: avg=round(sum(float(s) for s in scores[:5])/len(scores[:5]),1)
    verdict="Mentor review required (conflict/escalation)" if conflicts else "Human review required"
    constraint_status="Flagged" if conflicts else "No deterministic violation detected"
    agreement="Potential disagreement / verify" if conflicts else "No deterministic conflict detected"
    cite_list = ", ".join(f"{c['source']} ({c['section']})" for c in state.get("citations", [])) or "None retrieved"
    summary=f"""## Evaluation summary

**Recommendation:** {verdict}  
**Indicative score:** {avg:.1f}/5 (only where extractable from agent reports; not an automatic decision)  
**Resource check:** {constraint_status}  
**Evidence cited:** {cite_list}

### Review synthesis
- **Proposal Analyst** identified requirements and assessed problem relevance, innovation, and deliverables.
- **Feasibility & Budget Reviewer** checked resource limits, team size, duration, and itemized costs.
- **Review Agent (Technical Reviewer via A2A)** verified prior agent claims against evidence, flagged any unsupported claims, and assessed technical feasibility and risks.

### Required mentor checks
{chr(10).join('- '+c for c in conflicts) if conflicts else '- Review all three agent reports and confirm the evidence before approving.'}

**Important:** AI output is advisory. It does not approve a proposal, override departmental limits or replace mentor judgement.
"""
    revisions = []
    if max_budget > 15000:
        revisions.append("- **Budget:** Reduce prototype expenditure to <= INR 15,000 using open-source/free-tier tools (`resources.md | Resource Limits (Demo)`), and provide an itemized cost table.")
    if not any(term in proposal for term in ["team of", "team size", "members"]):
        revisions.append("- **Team Size:** Explicitly specify a team of 2–4 students and assign clear roles (`resources.md | Resource Limits (Demo)`, `departmental_guidelines.md`).")
    if not any(term in proposal for term in ["week", "weeks", "month", "months"]):
        revisions.append("- **Timeline:** Define an 8–12 week milestone schedule with weekly deliverables (`resources.md | Resource Limits (Demo)`).")
    if "contingency" not in proposal and "fallback" not in proposal:
        revisions.append("- **Contingency Plan:** Document a fallback plan if any paid API or external cloud service is unavailable (`resources.md | Resource Limits (Demo)`).")
    if "test" not in proposal:
        revisions.append("- **Testing Strategy:** Add a reproducible test plan (unit/integration tests and validation criteria) (`departmental_guidelines.md`).")
    if not revisions:
        revisions.append("- Keep current scope, budget, and timeline aligned with departmental guidelines; incorporate any technical recommendations from the Review Agent above before final mentor sign-off.")
    revised_proposal = f"""### Recommended Revised Proposal Structure

**Original Submission Excerpt:**
> {state['proposal'][:300].strip()}{'...' if len(state['proposal']) > 300 else ''}

**Actionable Revisions Required for Approval:**
{chr(10).join(revisions)}

**Escalation Status:** {"Mentor sign-off required due to resource/feasibility conflicts or missing evidence." if conflicts else "Ready for final mentor review."}
"""
    return {"conflicts":conflicts,"combined_review":summary,"revised_proposal":revised_proposal,"verdict":verdict,"average_score":avg,
            "constraint_status":constraint_status,"agreement":agreement}

graph=StateGraph(EvalState)
graph.add_node("rag_retrieval",retrieval_node)
graph.add_node("crewai_reviews",crew_node)
graph.add_node("a2a_technical_specialist",a2a_node)
graph.add_node("conflict_resolution",combine_node)
graph.set_entry_point("rag_retrieval")
graph.add_edge("rag_retrieval","crewai_reviews")
graph.add_edge("crewai_reviews","a2a_technical_specialist")
graph.add_edge("a2a_technical_specialist","conflict_resolution")
graph.add_edge("conflict_resolution",END)
compiled_graph=graph.compile()

def evaluate(proposal):
    state=compiled_graph.invoke({"proposal":proposal})
    return {k:state.get(k) for k in ["citations","agent_reviews","conflicts","combined_review","revised_proposal","verdict","average_score","constraint_status","agreement"]}
