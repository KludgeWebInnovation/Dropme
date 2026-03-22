import json
from pathlib import Path


def test_devcontainer_config_exposes_founder_cockpit_preview():
    config_path = Path(".devcontainer/devcontainer.json")

    assert config_path.exists()

    payload = json.loads(config_path.read_text())
    assert payload["name"] == "Founder Cockpit Preview"
    assert 8000 in payload["forwardPorts"]
    assert payload["portsAttributes"]["8000"]["label"] == "Founder Cockpit Preview"
    assert payload["portsAttributes"]["8000"]["onAutoForward"] == "openBrowser"
