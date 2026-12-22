FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py deploy_app.py ./
COPY data/ ./data/
COPY static/ ./static/
RUN useradd -m appuser
USER appuser
ENV ISO_LIVE=0
EXPOSE 8080
CMD ["sh","-c","exec uvicorn deploy_app:app --host 0.0.0.0 --port ${PORT:-8080} --no-access-log --workers 1"]
