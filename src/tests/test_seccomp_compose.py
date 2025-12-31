import yaml

def test_compose_has_seccomp_for_services():
    with open("docker-compose.yml", "r", encoding="utf-8") as f:
        compose = yaml.safe_load(f)
    services = compose.get("services", {})
    target = ["detector-ui", "dataset-generator", "model-trainer", "detector-cli", "es-exporter"]
    for s in target:
        assert s in services
        sec = services[s].get("security_opt", [])
        assert any(isinstance(x, str) and x.startswith("seccomp:") for x in sec), f"seccomp manquant pour {s}"
