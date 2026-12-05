FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home --uid 10001 gig && mkdir /data && chown gig:gig /data
COPY app.py manage.py invitations.py ./
USER gig
ENV GIGNADO_DB=/data/licenses.sqlite3
EXPOSE 8000
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8000"]
