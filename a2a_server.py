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

def gemini_review(proposal,evidence):
    if not settings.gemini_api_key:
        raise RuntimeError("Gemini API key is not configured for A2A specialist.")
    client=genai.Client(api_key=settings.gemini_api_key)
    prompt=f"""You are the Technical Reviewer specialist for a student project proposal. Evaluate technical feasibility, architecture, technology fit, testing strategy, risks, timeline and measurable deliverables. Ground policy claims in the retrieved evidence and cite filename + section. Explicitly distinguish missing information from violations. Return a concise markdown report with a verdict (technically plausible / needs improvement / constraint violation), a 0-5 technical score, strengths, concerns and evidence citations.
PROPOSAL:
{proposal}
RETRIEVED EVIDENCE:
{evidence}"""
    response=client.models.generate_content(model=settings.gemini_model,contents=prompt)
    return response.text or "Technical reviewer returned an empty response."

@app.post("/rpc")
def rpc(req:JsonRpc):
    if req.method!="message/send":
        return {"jsonrpc":"2.0","id":req.id,"error":{"code":-32601,"message":"Method not found"}}
    try:
        parts=req.params.get("message",{}).get("parts",[])
        text="\n".join(p.get("text","") for p in parts)
        data=json.loads(text)
        report=gemini_review(data.get("proposal",""),data.get("evidence",""))
        return {"jsonrpc":"2.0","id":req.id,"result":{"agent":"Technical Reviewer","status":"completed",
                "message":{"role":"agent","parts":[{"type":"text","text":report}]}}}
    except Exception as exc:
        return {"jsonrpc":"2.0","id":req.id,"error":{"code":-32000,"message":str(exc)}}

if __name__=="__main__":
    import uvicorn
    uvicorn.run(app,host="127.0.0.1",port=8765)
