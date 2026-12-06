
FROM python:3.12.8-slim

WORKDIR /app

COPY src/ ./src/
COPY data/ ./data/

RUN mkdir -p reports

CMD ["python", "-m", "src.main"]
