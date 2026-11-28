#!/bin/sh
set -e

mkdir -p /app/data

# Start separate-process A2A specialist on 127.0.0.1:8765
python a2a_server.py &

# Start FastAPI service on 0.0.0.0:8000
uvicorn api:app --host 0.0.0.0 --port 8000 &

# Start Streamlit UI on 0.0.0.0:${PORT:-8501}
exec streamlit run app.py --server.address 0.0.0.0 --server.port "${PORT:-8501}" --server.headless true
