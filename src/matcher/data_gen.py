import json
import random
from datetime import datetime, timedelta
from pathlib import Path

SEED = 42
START = datetime(2026, 1, 1)
END = datetime(2026, 6, 30, 23, 59, 59)

CITIES = ["Lahore", "Karachi", "Islamabad", "Faisalabad",
          "Multan", "Rawalpindi", "Peshawar", "Bahawalpur"]
TITLES = ["Data Analyst", "ML Engineer", "Backend Developer",
          "Data Engineer", "Frontend Developer", "DevOps Engineer"]

SKILL_ALIASES = {
    "Python": ["Python", "python", "PYTHON", "python3"],
    "SQL": ["SQL", "sql", "Sql"],
    "Node.js": ["Node.js", "NodeJS", "node js", "nodejs"],
    "JavaScript": ["JavaScript", "javascript", "JS", "js"],
    "React": ["React", "ReactJS", "react.js", "react"],
    "Machine Learning": ["Machine Learning", "machine learning", "ML", "ml"],
    "Docker": ["Docker", "docker"],
    "AWS": ["AWS", "aws", "Amazon Web Services"],
    "Pandas": ["Pandas", "pandas"],
    "FastAPI": ["FastAPI", "fastapi", "Fast API"],
    "Git": ["Git", "git", "GitHub"],
    "Excel": ["Excel", "excel", "MS Excel"],
}
CANONICAL = list(SKILL_ALIASES)
ALIAS_TO_CANON = {
    alias.strip().lower(): canon
    for canon, aliases in SKILL_ALIASES.items()
    for alias in aliases
}


def _messy_skill(rng, skill):
    text = rng.choice(SKILL_ALIASES[skill])
    if rng.random() < 0.2:
        text = text + " "  # stray trailing space
    return text


def _resume_text(city, years, raw_skills):
    skills = ", ".join(s.strip() for s in raw_skills) or "none listed"
    if years == 0:
        return f"Fresh graduate from {city}. Looking for a first role. Skills: {skills}."
    return f"{years} years of experience. Based in {city}. Worked with {skills}."


def generate_candidates(rng, n=300):
    rows = []
    for i in range(1, n + 1):
        if rng.random() < 0.2:  # sparse fresh-grad profile
            years = 0
            k = rng.randint(0, 3)
        else:
            years = rng.randint(1, 12)
            k = rng.randint(4, 9)
        skills = rng.sample(CANONICAL, k)
        raw = [_messy_skill(rng, s) for s in skills]
        city = rng.choice(CITIES)
        rows.append({
            "candidate_id": f"C{i:04d}",
            "city": city,
            "years_exp": years,
            "raw_skills": raw,
            "resume_text": _resume_text(city, years, raw),
        })
    return rows


def generate_jobs(rng, n=60):
    rows = []
    for i in range(1, n + 1):
        required = rng.sample(CANONICAL, rng.randint(2, 4))
        rest = [s for s in CANONICAL if s not in required]
        preferred = rng.sample(rest, rng.randint(1, 3))
        created = START + timedelta(days=rng.randint(0, 150), hours=rng.randint(0, 23))
        rows.append({
            "job_id": f"J{i:03d}",
            "title": rng.choice(TITLES),
            "required_skills": required,
            "preferred_skills": preferred,
            "created_at": created.isoformat(),
        })
    return rows


def generate_outcomes(rng, candidates, jobs, n=1200):
    rows = []
    seen = set()
    while len(rows) < n:
        c = rng.choice(candidates)
        j = rng.choice(jobs)
        pair = (c["candidate_id"], j["job_id"])
        if pair in seen:
            continue
        seen.add(pair)

        created = datetime.fromisoformat(j["created_at"])
        window = int((END - created).total_seconds())
        applied = created + timedelta(seconds=rng.randint(0, window))

        have = {ALIAS_TO_CANON[s.strip().lower()] for s in c["raw_skills"]}
        overlap = len(have & set(j["required_skills"])) / len(j["required_skills"])
        p = 0.05 + 0.5 * overlap + 0.02 * min(c["years_exp"], 10)

        rows.append({
            "candidate_id": c["candidate_id"],
            "job_id": j["job_id"],
            "applied_at": applied.isoformat(),
            "shortlisted": int(rng.random() < p),
        })
    rows.sort(key=lambda r: (r["applied_at"], r["candidate_id"], r["job_id"]))
    return rows


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, sort_keys=True) + "\n")


def generate_all(out_dir="data/synthetic", seed=SEED):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)  # one generator, created once, passed down

    candidates = generate_candidates(rng)
    jobs = generate_jobs(rng)
    outcomes = generate_outcomes(rng, candidates, jobs)

    write_jsonl(out / "candidates.jsonl", candidates)
    write_jsonl(out / "jobs.jsonl", jobs)
    write_jsonl(out / "outcomes.jsonl", outcomes)
    return out


if __name__ == "__main__":
    path = generate_all()
    print(f"Wrote synthetic data to {path}")