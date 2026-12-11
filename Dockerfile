FROM python:3.12-slim
WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY db ./db
COPY tests ./tests

# Don't run as root. /data is where the database file lives (mounted as a volume).
RUN useradd --create-home appuser && mkdir /data && chown appuser /data
USER appuser

ENV DATABASE_PATH=/data/transfers.db
EXPOSE 8000
# 1) create the database + sample data if it doesn't exist yet, 2) start the API
CMD ["sh", "-c", "python -m app.init_db && gunicorn -b 0.0.0.0:8000 app.main:app"]
