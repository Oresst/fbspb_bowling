FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY req.txt .
RUN pip install --no-cache-dir -r req.txt \
    && useradd --create-home django

COPY --chown=django:django . .
USER django
EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
