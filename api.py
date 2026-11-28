from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from workflow import evaluate
from database import init_db, create_proposal, save_evaluation, get_proposal, decide_proposal
from config import settings
import requests

app=FastAPI(title="ProjectEval API",version="1.0.0")
init_db()

class EvaluationRequest(BaseModel):
    proposal_text:str=Field(min_length=80)
    title:str="Untitled proposal"
    user_id:str|None=None

class ApprovalRequest(BaseModel):
    evaluation_id:str
    decision:str
    mentor:str
    notes:str=""

@app.get("/health")
def health(): return {"status":"ok","service":"ProjectEval API"}

@app.post("/evaluate")
def run_evaluation(req:EvaluationRequest):
    if not req.user_id:
        raise HTTPException(400,"user_id is required for API submissions")
    try:
        pid=create_proposal(req.user_id,req.title,req.proposal_text)
        result=evaluate(req.proposal_text)
        save_evaluation(pid,result)
        return {"evaluation_id":pid,"title":req.title,"status":"evaluated","evaluation":result}
    except Exception as exc:
        raise HTTPException(500,str(exc))

@app.post("/approval")
def approval(req:ApprovalRequest):
    if req.decision not in ("approve","reject"):
        raise HTTPException(400,"decision must be approve or reject")
    p=get_proposal(req.evaluation_id)
    if not p: raise HTTPException(404,"Proposal not found")
    decision="approved" if req.decision=="approve" else "rejected"
    decide_proposal(req.evaluation_id,decision,req.mentor,req.notes)
    return {"recorded":True,"decision":decision,"evaluation_id":req.evaluation_id}

@app.post("/n8n/log")
def n8n_log(payload:dict):
    # n8n may call this endpoint after writing to its own configured destination.
    return {"received":True,"evaluation_id":payload.get("evaluation_id"),"status":payload.get("decision","logged")}
