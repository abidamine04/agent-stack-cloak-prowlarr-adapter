FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --system cloakadapter \
    && useradd --system --gid cloakadapter cloakadapter

COPY --chown=cloakadapter:cloakadapter app ./app

USER cloakadapter
EXPOSE 8191

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8191", "--no-access-log"]
