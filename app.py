import os, subprocess, sys, time
import requests
import streamlit as st
from pathlib import Path
from pypdf import PdfReader
from auth import authenticate, register_user, ensure_admin, change_password
from database import init_db, create_proposal, list_user_proposals, list_all_proposals, get_proposal, save_evaluation, decide_proposal, dashboard_stats
from workflow import evaluate
from config import settings

st.set_page_config(page_title="ProjectEval | Student Project Proposal Evaluator", page_icon="🎓", layout="wide")
init_db()
ensure_admin()

@st.cache_resource
def _ensure_a2a_server():
    """Start the separate-process A2A server if not already running (e.g. on Streamlit Cloud)."""
    health_url = f"{settings.a2a_url.rstrip('/')}/health"
    try:
        if requests.get(health_url, timeout=1.5).ok:
            return True
    except Exception:
        pass
    env = os.environ.copy()
    if settings.gemini_api_key:
        env["GEMINI_API_KEY"] = settings.gemini_api_key
    if settings.gemini_model:
        env["GEMINI_MODEL"] = settings.gemini_model
    if settings.database_url:
        env["DATABASE_URL"] = settings.database_url
    subprocess.Popen([sys.executable, "a2a_server.py"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(10):
        time.sleep(0.5)
        try:
            if requests.get(health_url, timeout=1).ok:
                return True
        except Exception:
            pass
    return False

_ensure_a2a_server()

def inject_style():
    st.markdown("""
    <style>
    .block-container {padding-top: 1.6rem; max-width: 1250px;}
    [data-testid="stSidebar"] {border-right: 1px solid rgba(128,128,128,.2);}
    .hero {padding: 1.4rem 1.6rem; border-radius: 18px; background: linear-gradient(120deg,#172554,#1d4ed8); color:white; margin-bottom:1rem;}
    .hero h1 {color:white; margin:0;}
    .muted {opacity:.75;}
    div[data-testid="stMetric"] {border:1px solid rgba(128,128,128,.22); padding:12px; border-radius:12px;}
    </style>
    """, unsafe_allow_html=True)
inject_style()

def show_login():
    st.markdown('<div class="hero"><h1>🎓 ProjectEval</h1><p>Multi-agent student project proposal evaluation</p></div>', unsafe_allow_html=True)
    login_tab, signup_tab = st.tabs(["Sign in", "Create student account"])
    with login_tab:
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Sign in", type="primary", use_container_width=True)
        if submitted:
            user = authenticate(username.strip(), password)
            if user:
                st.session_state.user = user
                st.rerun()
            st.error("Invalid username or password.")
        st.caption("Admin demo login: **admin** / **Admin@123**. Change this password after first login.")
    with signup_tab:
        with st.form("signup_form"):
            name = st.text_input("Full name")
            username = st.text_input("Choose username")
            email = st.text_input("Email")
            password = st.text_input("Create password", type="password")
            confirm = st.text_input("Confirm password", type="password")
            ok = st.form_submit_button("Create account", type="primary", use_container_width=True)
        if ok:
            if not all([name.strip(), username.strip(), email.strip(), password]):
                st.error("Please complete all fields.")
            elif password != confirm:
                st.error("Passwords do not match.")
            elif len(password) < 8:
                st.error("Use at least 8 characters for the password.")
            else:
                success, message = register_user(name.strip(), username.strip(), email.strip(), password)
                (st.success if success else st.error)(message)

if "user" not in st.session_state:
    show_login()
    st.stop()

user = st.session_state.user
with st.sidebar:
    st.markdown("## ProjectEval")
    st.caption(f"Signed in as **{user['name']}**")
    st.caption(f"Role: `{user['role'].title()}`")
    if st.button("Change password", use_container_width=True):
        st.session_state.show_password = not st.session_state.get("show_password", False)
    if st.session_state.get("show_password"):
        with st.form("change_password"):
            old = st.text_input("Current password", type="password")
            new = st.text_input("New password", type="password")
            if st.form_submit_button("Update password"):
                ok, msg = change_password(user["id"], old, new)
                (st.success if ok else st.error)(msg)
    if st.button("Sign out", use_container_width=True):
        del st.session_state.user
        st.rerun()
    st.divider()
    st.caption("Gemini API: " + ("configured" if settings.gemini_api_key else "not configured"))
    st.caption("Database: " + ("Supabase Postgres" if settings.database_url else "Local SQLite"))
    st.caption("A2A specialist: " + settings.a2a_url)

def status_badge(status):
    return {"submitted":"🟡 Submitted","evaluated":"🔵 Awaiting mentor","approved":"🟢 Approved","rejected":"🔴 Revision required"}.get(status, status)

def proposal_form():
    st.subheader("Submit a project proposal")
    st.write("Enter the proposal details or upload a PDF/text file. The evaluator compares your proposal with the supplied rubric, resource limits and departmental guidelines.")
    uploaded = st.file_uploader("Upload proposal (.pdf or .txt)", type=["pdf","txt"], key="proposal_upload")
    extracted = ""
    if uploaded:
        try:
            if uploaded.name.lower().endswith(".pdf"):
                extracted = "\n".join(page.extract_text() or "" for page in PdfReader(uploaded).pages)
            else:
                extracted = uploaded.getvalue().decode("utf-8", errors="replace")
        except Exception as exc:
            st.error(f"Could not read the uploaded file: {exc}")
    with st.form("proposal_submit"):
        title = st.text_input("Project title", placeholder="e.g. Campus Lost-and-Found Tracker")
        abstract = st.text_area("Proposal content", value=extracted, height=260, placeholder="Describe the problem, objectives, methodology, technology, team, timeline, budget, risks, testing and deliverables...")
        submitted = st.form_submit_button("Submit proposal", type="primary", use_container_width=True)
    if submitted:
        if not title.strip() or len(abstract.strip()) < 80:
            st.error("Enter a project title and proposal details (at least 80 characters).")
        else:
            pid = create_proposal(user["id"], title.strip(), abstract.strip())
            st.success(f"Proposal submitted successfully. Reference: {pid}")
            st.session_state.active_proposal = pid
            st.rerun()

def render_evaluation(p):
    ev = p.get("evaluation") or {}
    if not ev:
        st.info("This proposal has not been evaluated yet.")
        return
    st.markdown(f"### Overall result: {ev.get('verdict','Review required')}")
    a,b,c = st.columns(3)
    a.metric("Rubric score", f"{ev.get('average_score',0):.1f}/5")
    b.metric("Resource constraints", ev.get("constraint_status","Not checked"))
    c.metric("Agent agreement", ev.get("agreement","Review required"))
    st.markdown("#### Combined evaluation")
    st.markdown(ev.get("combined_review",""))
    if ev.get("revised_proposal"):
        with st.expander("Revised proposal recommendations", expanded=True):
            st.markdown(ev.get("revised_proposal", ""))
    st.markdown("#### Individual agent reviews")
    for label, key in [("Proposal Analyst","analyst"),("Budget Reviewer","budget"),("Technical Reviewer (A2A)","technical")]:
        with st.expander(label, expanded=(key=="analyst")):
            st.markdown(ev.get("agent_reviews",{}).get(key,"No review returned."))
    st.markdown("#### Retrieved evidence and citations")
    for item in ev.get("citations",[]):
        with st.expander(f"{item.get('source')} — {item.get('section')} | relevance {item.get('score',0):.2f}"):
            st.write(item.get("text",""))
    if ev.get("conflicts"):
        st.warning("Conflicts / escalation flags")
        for issue in ev["conflicts"]:
            st.write("• " + issue)

if user["role"] == "admin":
    st.markdown('<div class="hero"><h1>Admin dashboard</h1><p>Review submissions, inspect agent findings and record mentor decisions.</p></div>', unsafe_allow_html=True)
    stats = dashboard_stats()
    cols = st.columns(4)
    for col, (label, value) in zip(cols, [("Total proposals",stats["total"]),("Awaiting review",stats["pending"]),("Approved",stats["approved"]),("Revision required",stats["rejected"])]):
        col.metric(label, value)
    st.divider()
    proposals = list_all_proposals()
    if not proposals:
        st.info("No student proposals have been submitted yet.")
    else:
        selected = st.selectbox("Select a proposal", proposals, format_func=lambda x: f"{x['title']} — {x['student_name']} ({x['status']})")
        p = get_proposal(selected["id"])
        if p:
            left,right = st.columns([2,1])
            with left:
                st.subheader(p["title"])
                st.caption(f"Submitted by {p['student_name']} • {p['created_at']} • {status_badge(p['status'])}")
                with st.expander("Full proposal", expanded=True):
                    st.text(p["content"])
                if not p.get("evaluation"):
                    if st.button("Run AI evaluation", type="primary"):
                        if not settings.gemini_api_key:
                            st.error("Add GEMINI_API_KEY to your .env file, then restart the app.")
                        else:
                            with st.spinner("Running RAG, CrewAI agents, LangGraph and A2A technical review..."):
                                try:
                                    result = evaluate(p["content"])
                                    save_evaluation(p["id"], result)
                                    st.success("Evaluation completed. Review the findings below.")
                                    st.rerun()
                                except Exception as exc:
                                    st.error(f"Evaluation failed: {exc}")
                else:
                    render_evaluation(p)
            with right:
                st.subheader("Mentor decision")
                st.write("The AI result is advisory. A mentor must approve or request revisions.")
                mentor = st.text_input("Mentor name", key="mentor_name")
                notes = st.text_area("Decision notes", key="mentor_notes")
                if p.get("status") == "evaluated":
                    if st.button("Approve evaluation", type="primary", use_container_width=True):
                        if not mentor.strip():
                            st.error("Enter mentor name.")
                        else:
                            decide_proposal(p["id"], "approved", mentor.strip(), notes.strip())
                            st.success("Evaluation approved.")
                            st.rerun()
                    if st.button("Reject / request revision", use_container_width=True):
                        if not mentor.strip() or not notes.strip():
                            st.error("Enter mentor name and revision notes.")
                        else:
                            decide_proposal(p["id"], "rejected", mentor.strip(), notes.strip())
                            st.warning("Revision requested.")
                            st.rerun()
                elif p["status"] in ("approved","rejected"):
                    st.success(f"Decision: {p['status'].title()}")
                    st.write(f"Mentor: {p.get('mentor','')}")
                    st.write(p.get("decision_notes",""))
                else:
                    st.info("Run the AI evaluation before recording a mentor decision.")
                st.divider()
                st.caption("n8n integration")
                st.write("After configuring the exported n8n workflow and SMTP credentials, send the approved evaluation to your test inbox from the approval webhook.")
                st.code(settings.n8n_approval_webhook, language="text")
else:
    st.markdown('<div class="hero"><h1>Student dashboard</h1><p>Submit proposals and track evaluation and mentor decisions.</p></div>', unsafe_allow_html=True)
    mine = list_user_proposals(user["id"])
    x,y,z = st.columns(3)
    x.metric("My proposals", len(mine))
    y.metric("Awaiting mentor", sum(1 for p in mine if p["status"]=="evaluated"))
    z.metric("Approved", sum(1 for p in mine if p["status"]=="approved"))
    tab1,tab2 = st.tabs(["New proposal","My submissions"])
    with tab1:
        proposal_form()
    with tab2:
        if not mine:
            st.info("You have not submitted a proposal yet.")
        for p in mine:
            with st.expander(f"{p['title']} — {status_badge(p['status'])}"):
                st.caption(f"Submitted: {p['created_at']}")
                st.write(p["content"])
                render_evaluation(p)
                if p["status"] == "rejected":
                    st.error("Mentor feedback: " + (p.get("decision_notes") or "Please contact your mentor."))
                elif p["status"] == "approved":
                    st.success("Your proposal evaluation has been approved by the mentor.")
