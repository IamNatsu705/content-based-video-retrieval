FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN groupadd --system cbvr && useradd --system --gid cbvr --home-dir /app cbvr
COPY --chown=cbvr:cbvr . .
ENV PYTHONPATH=/app/src
USER cbvr

EXPOSE 8000
CMD ["uvicorn", "cbvr.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
