import json

import pytest

from matcher.taxonomy.normalizer import TAXONOMY_PATH, SkillMatcher, extract_skills


def skills(text):
    return extract_skills(text)["canonical_skills"]


# ---- the exact example from the task brief --------------------------------

def test_resume_and_job_spellings_agree():
    resume = skills("NodeJS, Vue 3, C++, sklearn")
    job = skills("Node.js, Vue.js, C++, scikit-learn")
    assert resume == job == ["cpp", "nodejs", "scikit-learn", "vue"]


# ---- punctuation-heavy skills ----------------------------------------------

def test_cpp_is_not_c():
    assert skills("C++") == ["cpp"]


def test_csharp_is_not_c():
    assert skills("Senior C# developer") == ["csharp"]


def test_dotnet_and_aspnet():
    assert skills("Built APIs with .NET and ASP.NET") == ["dotnet"]


@pytest.mark.parametrize("text", ["NodeJS", "Node.js", "node js", "NODE.JS"])
def test_nodejs_spellings(text):
    assert skills(text) == ["nodejs"]


@pytest.mark.parametrize("text", ["Vue 3", "Vue.js", "vue3", "VueJS"])
def test_vue_spellings(text):
    assert skills(text) == ["vue"]


def test_separators_do_not_hide_skills():
    assert skills("Python/SQL;Docker,Git") == ["docker", "git", "python", "sql"]


def test_sentence_ending_period_still_matches():
    assert skills("I know Python. I also write Go.") == ["go", "python"]


# ---- false-positive traps ---------------------------------------------------

def test_go_is_not_inside_google_or_good():
    assert skills("Google Sheets & good leadership") == []


def test_go_matches_when_standalone():
    assert skills("Python, Go, Rust") == ["go", "python", "rust"]


def test_r_is_not_inside_react():
    assert skills("React") == ["react"]


def test_r_matches_when_standalone():
    assert skills("Statistics in R, Python") == ["python", "r", "statistics"]


@pytest.mark.parametrize("text", ["R&D team", "R & D budget", "R-squared score", "Go-to-market plan"])
def test_strict_aliases_skip_common_phrases(text):
    assert skills(text) == []


def test_java_is_not_javascript():
    assert skills("JavaScript") == ["javascript"]
    assert skills("Java and JavaScript") == ["java", "javascript"]


def test_sql_is_not_inside_postgresql_or_nosql():
    assert skills("PostgreSQL") == ["postgresql"]
    assert skills("NoSQL databases") == []


def test_excel_the_verb_is_not_excel_the_tool():
    assert skills("I excel at teamwork") == []
    assert skills("Advanced MS Excel") == ["excel"]


# ---- duplicates, whitespace, empty input -----------------------------------

def test_duplicates_collapse_to_one_skill():
    result = extract_skills("Python python PYTHON py")
    assert result["canonical_skills"] == ["python"]
    assert result["matched_aliases"] == ["py", "python"]


def test_different_aliases_of_one_skill_are_all_reported():
    result = extract_skills("sklearn, scikit-learn and scikit learn")
    assert result["canonical_skills"] == ["scikit-learn"]
    assert result["matched_aliases"] == ["scikit learn", "scikit-learn", "sklearn"]


def test_extra_whitespace_inside_an_alias():
    assert skills("machine    learning") == ["machine-learning"]


@pytest.mark.parametrize("text", ["", "   ", "\n\t", None, 42])
def test_empty_or_invalid_input(text):
    assert extract_skills(text) == {"canonical_skills": [], "matched_aliases": []}


def test_output_is_sorted_and_unique():
    result = extract_skills("Docker, AWS, Python, docker, aws")
    assert result["canonical_skills"] == sorted(set(result["canonical_skills"]))
    assert result["matched_aliases"] == sorted(set(result["matched_aliases"]))


def test_realistic_resume_paragraph():
    text = (
        "Built REST APIs in FastAPI and Node.js, trained models with sklearn and "
        "PyTorch, deployed with Docker on AWS (CI/CD via GitHub Actions). "
        "Strong in Excel and good leadership."
    )
    assert skills(text) == [
        "aws", "ci-cd", "docker", "excel", "fastapi",
        "github-actions", "nodejs", "pytorch", "rest-api", "scikit-learn",
    ]


# ---- taxonomy file health ---------------------------------------------------

def test_taxonomy_meets_size_requirements():
    taxonomy = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    assert len(taxonomy) >= 60
    assert sum(len(aliases) for aliases in taxonomy.values()) >= 80


def test_no_alias_belongs_to_two_skills():
    taxonomy = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    SkillMatcher(taxonomy)  # raises ValueError on a conflict


def test_conflicting_taxonomy_is_rejected():
    with pytest.raises(ValueError):
        SkillMatcher({"alpha": ["shared"], "beta": ["shared"]})
