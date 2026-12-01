FROM python:3.12-slim
WORKDIR /srv
COPY app.py .
ENV DB_PATH=/tmp/links.db PYTHONUNBUFFERED=1
CMD ["python", "app.py"]
