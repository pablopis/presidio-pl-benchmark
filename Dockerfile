FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && \
    python -m spacy download en_core_web_lg && \
    python -m spacy download pl_core_news_lg || true

COPY . .

RUN mkdir -p data results

# Generate dataset at build time
RUN python generate_dataset.py

CMD ["python", "benchmark.py", "--config", "both"]
