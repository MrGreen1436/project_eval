FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN sed -i 's/\r$//' /app/start.sh && chmod +x /app/start.sh && mkdir -p /app/data

EXPOSE 8501 8000 8765

CMD ["/app/start.sh"]
