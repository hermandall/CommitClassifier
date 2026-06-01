from pathlib import Path


def test_dockerfile_installs_cpu_only_torch_before_general_requirements():
    dockerfile = Path("Dockerfile").read_text()

    assert "https://download.pytorch.org/whl/cpu" in dockerfile
    assert "torch==" not in Path("requirements.txt").read_text()
    assert "requirements-docker.txt" in dockerfile


def test_docker_compose_exposes_commit_limit_configuration():
    compose = Path("docker-compose.yml").read_text()

    assert "COMMIT_LIMIT=100" in compose
    assert "USE_HEURISTICS=true" in compose
    assert "HEURISTIC_CONFIDENCE_THRESHOLD=0.85" in compose
