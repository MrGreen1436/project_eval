from crewai import Agent, Task, Crew, Process, LLM
from config import settings

def _llm(model_name=None):
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is missing. Add it to .env and restart.")
    return LLM(model=f"gemini/{model_name or settings.gemini_model}", api_key=settings.gemini_api_key,
               temperature=0.2, max_tokens=1800)

def run_crew_reviews(proposal, evidence):
    last_exc = None
    for model_name in dict.fromkeys([settings.gemini_model, "gemini-3.8-flash", "gemini-3.5-flash-lite"]):
        try:
            llm = _llm(model_name)
            analyst=Agent(role="Proposal Analyst",
                goal="Evaluate problem clarity, relevance, innovation, learning value and deliverables against the supplied rubric.",
                backstory="You are a careful academic proposal analyst. You distinguish evidence from assumptions and never invent policy.",
                llm=llm, verbose=False, allow_delegation=False)
            budget=Agent(role="Budget Reviewer",
                goal="Check team size, project duration, itemized costs, budget cap and resource availability.",
                backstory="You are a strict resource and budget reviewer who flags every missing or over-limit item.",
                llm=llm, verbose=False, allow_delegation=False)
            t1=Task(description=f"""Review the proposal using ONLY the supplied evidence. Give 0-5 scores for problem clarity/relevance, innovation/learning value, and deliverables/measurable outcomes. Explain strengths, weaknesses, missing evidence, and cite source filename + section for every policy/rubric claim. If evidence is absent, say so. Do not make the final approval decision.
PROPOSAL:
{proposal}
RETRIEVED EVIDENCE:
{evidence}""",
                expected_output="Structured Proposal Analyst report with three numeric scores, strengths, gaps and source/section citations.",agent=analyst)
            t2=Task(description=f"""Review feasibility and resources using ONLY the evidence. Check team size, duration, INR budget cap, itemized costs, open-source preference, contingency for paid services, testing and technical feasibility. Identify explicit violations separately from missing information. Cite source filename + section. Do not make final approval decision.
PROPOSAL:
{proposal}
RETRIEVED EVIDENCE:
{evidence}""",
                expected_output="Structured Budget Reviewer report with constraint checks, missing information, costs and citations.",agent=budget)
            crew=Crew(agents=[analyst,budget],tasks=[t1,t2],process=Process.sequential,verbose=False)
            result=crew.kickoff()
            return {"analyst":str(result.tasks_output[0]) if result.tasks_output else str(result),
                    "budget":str(result.tasks_output[1]) if len(result.tasks_output)>1 else "Budget review output unavailable."}
        except Exception as exc:
            last_exc = exc
            if "404" in str(exc) or "not found" in str(exc).lower() or "no longer" in str(exc).lower():
                continue
            raise
    raise last_exc
