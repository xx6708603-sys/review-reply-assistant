# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-08

### Added

- Sentiment and topic classification with Chinese/English rule dictionaries,
  negative-phrase masking, star-rating adjustment, and configurable topics
  (`classifier.py`).
- Reply draft generation by sentiment x topic with merchant information
  injection (shop name, contact, compensation policy) and three tone levels:
  formal, friendly, concise (`generator.py`).
- Negative-review alerts: 1-2 star ratings and negative sentiment raise
  warnings; complaint, refund and food-safety keywords escalate
  (`alerts.py`).
- Reply quality checks: banned words, overpromise wording, length limits,
  and medical/legal sensitive-topic flags that route replies to humans
  (`quality.py`).
- Batch CSV import with flexible headers, full-pipeline processing,
  statistics (distributions, alert rate, response-time suggestions), and
  Markdown/JSON/CSV report export (`report.py`).
- Demo script (`examples/demo.py`) and 80 unit tests, including randomised
  cross-checks against brute-force counters.
