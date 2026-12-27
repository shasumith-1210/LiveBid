FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p /app/uploads

EXPOSE 5000

CMD ["sh", "-c", "flask --app run.py db upgrade && exec gunicorn --worker-class gthread --workers 1 --threads 100 --timeout 120 --bind 0.0.0.0:5000 run:app"]
