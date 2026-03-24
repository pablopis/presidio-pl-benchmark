# Presidio PII Detection Benchmark — Polish Language

**How well does Microsoft Presidio detect PII in Polish banking text?**

This benchmark compares vanilla Presidio against Presidio with custom Polish recognizers on a synthetic dataset of 300 Polish-language banking sentences.

## Why This Matters

Banks deploying LLMs under DORA and EU AI Act need PII pre-filtering before data reaches external model providers. Presidio is an open-source option — but how well does it actually work for Polish (and other non-English EU languages)?

This repo answers that question with hard numbers.

## Results

On the current 312-sample synthetic benchmark dataset, adding custom Polish recognizers and Polish spaCy NLP materially improves detection quality versus vanilla Presidio.

| Configuration | Precision | Recall | F1 |
|---|---:|---:|---:|
| Vanilla Presidio (`en`) | 38.18% | 52.10% | 44.07% |
| Custom PL Recognizers (`pl` NLP) | 59.30% | 97.33% | 73.70% |

### Key takeaways

- **PERSON**: improved from `69.10%` F1 to `97.40%` F1
- **PL_PESEL**: improved from `0.00%` recall to `98.91%` recall
- **PL_NIP**: improved from `0.00%` recall to `98.25%` recall
- **PL_IBAN**: improved from `63.74%` F1 to `81.05%` F1
- **PL_PHONE**: improved from `31.65%` F1 to `58.88%` F1

This makes the benchmark useful not just as a demo, but as evidence that language-specific recognizers are necessary for production-grade PII detection in Polish banking workflows.

## Custom Recognizers

| Recognizer | Entity Type | Method | Validation |
|---|---|---|---|
| `PeselRecognizer` | `PL_PESEL` | Regex + checksum (mod-11) | Date validation + check digit |
| `PolishIbanRecognizer` | `PL_IBAN` | Regex + ISO 13616 mod-97 | Full IBAN checksum |
| `NipRecognizer` | `PL_NIP` | Regex + weighted checksum | 9-weight validation |
| `PolishPhoneRecognizer` | `PL_PHONE` | Regex + context | +48 / 9-digit mobile formats |

All recognizers include **context boosting** — confidence increases when PII-related keywords (e.g., "PESEL", "konto", "NIP") appear nearby.

## Quick Start

### Option A: Local Python

```bash
chmod +x run.sh
./run.sh
```

### Option B: Docker

```bash
docker build -t presidio-pl-benchmark .
docker run --rm presidio-pl-benchmark
```

### Option C: Step by step

```bash
pip install -r requirements.txt
python -m spacy download en_core_web_lg
python -m spacy download pl_core_news_lg   # optional, improves PERSON detection

python generate_dataset.py                  # creates data/pl_pii_dataset.json
python benchmark.py --config both           # runs vanilla + custom comparison
```

## Project Structure

```
presidio-pl-benchmark/
├── recognizers/
│   ├── __init__.py
│   ├── pesel_recognizer.py      # PESEL with checksum validation
│   ├── iban_recognizer.py       # Polish IBAN with ISO 13616
│   ├── nip_recognizer.py        # NIP tax ID with checksum
│   └── phone_recognizer.py      # Polish phone number formats
├── data/
│   └── pl_pii_dataset.json      # generated synthetic dataset
├── results/
│   └── benchmark_results.json   # benchmark output
├── generate_dataset.py          # synthetic data generator (300 samples)
├── benchmark.py                 # main benchmark script
├── run.sh                       # one-command setup & run
├── Dockerfile                   # reproducible container
├── requirements.txt
└── README.md
```

## What Gets Measured

For each entity type (PERSON, PL_PESEL, PL_IBAN, PL_NIP, PL_PHONE, EMAIL_ADDRESS):

- **Precision** — of all entities Presidio detected, how many were correct?
- **Recall** — of all entities in the dataset, how many did Presidio find?
- **F1** — harmonic mean of precision and recall

Span matching uses **IoU ≥ 0.5** (Intersection over Union) to handle partial matches.

## Two Configurations Compared

| Config | NLP Model | Custom Recognizers | Expected Strength |
|---|---|---|---|
| **Vanilla** | `en_core_web_lg` | None | Good for EMAIL, weak for PL-specific PII |
| **Custom** | `pl_core_news_lg` + `en_core_web_lg` | PESEL, IBAN, NIP, Phone | Strong for all PL entity types |

## Extending

To add a new recognizer (e.g., REGON, Polish ID card number):

1. Create `recognizers/your_recognizer.py` implementing `LocalRecognizer`
2. Add it to `recognizers/__init__.py`
3. Register it in `benchmark.py` → `create_custom_analyzer()`
4. Add ground truth generation to `generate_dataset.py`
5. Re-run benchmark

## Regulatory Context

This benchmark supports PII pre-filtering architectures for:

- **GDPR Art. 25** — Data Protection by Design
- **EU AI Act Art. 10** — Data Governance for AI systems
- **DORA Art. 9** — Audit trail for data protection controls

## Author

**Paweł Pisarski** — Solution Architect — AI Platforms

## License

MIT
