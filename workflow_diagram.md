```mermaid
flowchart TD
 A[Student signs in] --> B[Submit proposal]
 B --> C[Streamlit user dashboard]
 C --> D[LangGraph shared state]
 D --> E[RAG retrieves rubric, resource limits and guidelines]
 E --> F[CrewAI Proposal Analyst]
 F --> G[CrewAI Budget Reviewer]
 G --> H[JSON-RPC A2A request]
 H --> I[Separate-process Gemini Technical Reviewer]
 I --> J[Conflict and constraint synthesis]
 J --> K[Admin dashboard: mentor review]
 K --> L{Mentor decision}
 L -->|Approve| M[n8n approval webhook]
 L -->|Reject| N[Revision feedback visible to student]
 M --> O[Log result]
 O --> P[Send approved evaluation email]
```
