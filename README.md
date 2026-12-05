# resume-matcher-ai

Reproducible synthetic data for a resume-to-job matching project.
Runs on a normal laptop CPU, with no paid API keys.

## Setup (3 steps)

1. Clone and enter the repo, then create a virtual environment:
   ```
   python -m venv .venv
   .venv\Scripts\activate        # Windows
   source .venv/bin/activate     # Linux / macOS
   ```
2. Install pinned dependencies:
   ```
   pip install -r requirements.txt
   ```
3. Generate the dataset:
   ```
   python src/matcher/data_gen.py
   ```

Output goes to `data/synthetic/`: 300 candidates, 60 jobs, 1,200 application outcomes (seed 42).

## Run the tests

```
pytest
```

The tests check that two runs with the same seed produce byte-identical files.

## Notes

Copy `.env.example` to `.env` for local config. Never commit `.env`.