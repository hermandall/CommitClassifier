from app.services.classifier import ClassifierService


def test_dependency_commit_uses_file_roles_without_substring_false_positive():
    primary, secondary = ClassifierService.run_heuristics(
        "update dependencies",
        ["backend/requirements.txt"],
    )

    assert primary is None
    assert secondary == ["Dependency"]


def test_test_file_changes_are_preventive_even_when_message_says_add():
    primary, secondary = ClassifierService.run_heuristics(
        "add tests for parser",
        ["tests/test_parser.py"],
    )

    assert primary == "Preventive"
    assert secondary == ["Test"]


def test_vague_add_commit_is_not_high_confidence_heuristic():
    primary, secondary = ClassifierService.run_heuristics(
        "add app skeleton",
        ["app.py"],
    )

    assert primary is None
    assert secondary == []


def test_heuristic_result_exposes_confidence_for_auditing():
    result = ClassifierService.run_heuristics_with_confidence(
        "fix crash on startup",
        ["app.py"],
    )

    assert result.primary == "Corrective"
    assert result.confidence >= 0.9
    assert result.secondary_tags == []


def test_ci_matches_as_word_not_inside_unrelated_words():
    primary, secondary = ClassifierService.run_heuristics(
        "update dependencies",
        [".github/workflows/ci.yml"],
    )

    assert primary == "Preventive"
    assert secondary == ["Build/CI"]


def test_ci_word_in_message_is_preventive():
    primary, secondary = ClassifierService.run_heuristics(
        "fix ci pipeline",
        [".github/workflows/ci.yml"],
    )

    assert primary == "Preventive"
    assert secondary == ["Build/CI"]


def test_requirements_txt_is_dependency_not_documentation():
    primary, secondary = ClassifierService.run_heuristics(
        "bump dependencies",
        ["requirements.txt"],
    )

    assert primary is None
    assert secondary == ["Dependency"]


def test_dependency_word_does_not_match_ci_substring():
    primary, secondary = ClassifierService.run_heuristics(
        "update dependencies",
        ["src/app.py"],
    )

    assert primary is None
    assert secondary == []


def test_documentation_file_gets_documentation_tag():
    primary, secondary = ClassifierService.run_heuristics(
        "update README",
        ["docs/README.md"],
    )

    assert primary is None
    assert secondary == ["Documentation"]
