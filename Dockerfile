FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY req.txt .
RUN pip install --no-cache-dir -r req.txt \
    && useradd --create-home django \
    && install -d -o django -g django /app/staticfiles

COPY --chown=django:django . .
USER django
EXPOSE 8000
CMD ["sh", "docker/start-web.sh"]
