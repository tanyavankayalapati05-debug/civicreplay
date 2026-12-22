FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements-api.txt ./
RUN python -m pip install --no-cache-dir -r requirements-api.txt && mkdir -p data
COPY api.py changes.py civicreplay.py dashboard.py insights.py replay.py source_report.py sources.py ./
COPY dashboard/ ./dashboard/
USER 10001:10001
EXPOSE 8001
HEALTHCHECK --interval=15s --timeout=5s --start-period=8s --retries=3 CMD ["python","-c","from urllib.request import urlopen; urlopen('http://127.0.0.1:8001/api/v1/health',timeout=4).close()"]
CMD ["python","-m","uvicorn","dashboard:app","--host","0.0.0.0","--port","8001"]
