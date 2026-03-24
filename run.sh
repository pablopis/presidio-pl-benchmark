#!/bin/bash
set -e

echo "══════════════════════════════════════════════"
echo "  Presidio PL Benchmark — Setup & Run"
echo "══════════════════════════════════════════════"

# Create and activate virtual environment
if [ ! -d ".venv" ]; then
  echo "→ Creating virtual environment..."
  python3 -m venv .venv
fi

VENV_PYTHON="$(pwd)/.venv/bin/python"

# Install dependencies
echo "→ Installing Python dependencies..."
"$VENV_PYTHON" -m pip install --upgrade pip -q
"$VENV_PYTHON" -m pip install -r requirements.txt -q

# Download spaCy models
echo "→ Downloading spaCy English model (default)..."
"$VENV_PYTHON" -m spacy download en_core_web_lg -q

echo "→ Downloading spaCy Polish model..."
"$VENV_PYTHON" -m spacy download pl_core_news_lg -q || echo "⚠ Polish model not available, will use English NLP"

# Create output dirs
mkdir -p data results

# Generate dataset
echo ""
echo "→ Generating synthetic Polish PII dataset..."
"$VENV_PYTHON" generate_dataset.py

# Run benchmark
echo ""
echo "→ Running benchmark: Vanilla vs Custom..."
echo ""
"$VENV_PYTHON" benchmark.py --config both

echo ""
echo "══════════════════════════════════════════════"
echo "  Done! Results in results/benchmark_results.json"
echo "══════════════════════════════════════════════"
