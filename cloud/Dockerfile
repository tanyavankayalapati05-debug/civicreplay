FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements-api.txt ./
RUN python -m pip install --no-cache-dir -r requirements-api.txt
COPY api.py changes.py civicreplay.py dashboard.py insights.py replay.py source_report.py sources.py ./
COPY dashboard/ ./dashboard/
COPY cloud/ ./cloud/
RUN python cloud/prepare.py --restore && rm -r cloud
USER 10001:10001
EXPOSE 10000
CMD ["sh","-c","exec python -m uvicorn dashboard:app --host 0.0.0.0 --port ${PORT:-10000}"]
