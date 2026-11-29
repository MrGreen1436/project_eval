"""Separate-process A2A specialist. Exposes an Agent Card and JSON-RPC message/send."""
from fastapi import FastAPI
from pydantic import BaseModel
from config import settings
from google import genai
import json, re

app=FastAPI(title="ProjectEval Technical Reviewer A2A Agent",version="1.0.0")

@app.get("/.well-known/agent.json")
def agent_card():
    return {"name":"ProjectEval Technical Reviewer","description":"Independent technical feasibility and testing specialist",
            "url":settings.a2a_url,"version":"1.0.0","capabilities":{"streaming":False},
            "skills":[{"id":"technical-review","name":"Technical proposal review","description":"Architecture, feasibility, testing, risk and deliverables review"}]}

@app.get("/health")
def health(): return {"status":"ok","agent":"Technical Reviewer","process":"separate"}

class JsonRpc(BaseModel):
    jsonrpc:str="2.0"
    method:str
    params:dict={}
    id:str|int|None=None

def gemini_review(proposal, evidence, prior_reviews=None):
    if not settings.gemini_api_key:
        raise RuntimeError("Gemini API key is not configured for A2A specialist.")
    client=genai.Client(api_key=settings.gemini_api_key)
    prior_block = ""
    if prior_reviews:
        prior_block = f"""
PRIOR AGENT REVIEWS TO VERIFY:
--- Proposal Analyst ---
{prior_reviews.get('analyst', 'N/A')}

--- Feasibility & Budget Reviewer ---
{prior_reviews.get('budget', 'N/A')}
"""
    prompt=f"""You are the Review & Technical Feasibility Agent for a student project proposal.
Your responsibilities:
1. Check the Proposal Analyst and Feasibility/Budget Reviewer recommendations against the RETRIEVED EVIDENCE. Explicitly call out, correct, or escalate any claim that is unsupported or contradicts the evidence.
2. Evaluate technical feasibility, architecture, technology fit, testing strategy, risks, timeline, and measurable deliverables.
3. Ground every policy claim in the retrieved evidence and cite filename + section. Explicitly distinguish missing information from policy violations.
4. Provide concrete **Revised Proposal Recommendations** (specific edits to scope, budget, timeline, team, risks, or testing) to resolve gaps/conflicts.
Return a concise markdown report with:
- Verdict (`technically plausible` / `needs improvement` / `constraint violation` / `escalation required`)
- 0-5 technical score
- Verification of prior agent claims (any corrections or escalations)
- Strengths & concerns
- Revised proposal recommendations
- Evidence citations

PROPOSAL:
{proposal}
RETRIEVED EVIDENCE:
{evidence}
{prior_block}"""
    last_exc = None
    for model_name in dict.fromkeys([settings.gemini_model, "gemini-3.8-flash", "gemini-3.5-flash-lite"]):
        try:
            response = client.models.generate_content(model=model_name, contents=prompt)
            return response.text or "Technical reviewer returned an empty response."
        except Exception as exc:
            last_exc = exc
            if "404" in str(exc) or "not found" in str(exc).lower() or "no longer" in str(exc).lower():
                continue
            raise
    raise last_exc

@app.post("/rpc")
def rpc(req:JsonRpc):
    if req.method!="message/send":
        return {"jsonrpc":"2.0","id":req.id,"error":{"code":-32601,"message":"Method not found"}}
    try:
        parts=req.params.get("message",{}).get("parts",[])
        text="\n".join(p.get("text","") for p in parts)
        data=json.loads(text)
        report=gemini_review(data.get("proposal",""),data.get("evidence",""),data.get("prior_reviews"))
        return {"jsonrpc":"2.0","id":req.id,"result":{"agent":"Technical Reviewer","status":"completed",
                "message":{"role":"agent","parts":[{"type":"text","text":report}]}}}
    except Exception as exc:
        return {"jsonrpc":"2.0","id":req.id,"error":{"code":-32000,"message":str(exc)}}

if __name__=="__main__":
    import uvicorn
    uvicorn.run(app,host="127.0.0.1",port=8765)
