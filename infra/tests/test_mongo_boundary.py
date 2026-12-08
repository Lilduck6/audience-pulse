"""Few places talk to MongoDB or hold its administrator, so the separation is checked there."""

import ast
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
PACKAGES = ("api/pulse_api", "data/pulse_data")
ALLOWED = {"data/pulse_data/mongo.py", "api/pulse_api/alert_store.py"}
ALERT_SERVICES = {"mongo", "alerts-init"}


def _imports_the_driver(path: Path) -> bool:
    """Tell whether a source file imports pymongo or bson."""
    names: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            names.append(node.module or "")
    return any(name.split(".")[0] in {"pymongo", "bson"} for name in names)


def _services() -> dict[str, dict]:
    """Read the services of the local Compose file."""
    return yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))["services"]


def test_only_the_alert_modules_import_the_mongodb_driver() -> None:
    found = {
        path.relative_to(ROOT).as_posix()
        for package in PACKAGES
        for path in (ROOT / package).rglob("*.py")
        if _imports_the_driver(path)
    }
    assert found == ALLOWED


def test_the_api_never_uses_the_administrator() -> None:
    for path in (ROOT / "api/pulse_api").rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        assert "AlertsAdmin" not in source, path
        assert "MONGO_ADMIN_URL" not in source, path


def test_only_the_alert_services_receive_the_administrator() -> None:
    holders = {
        name
        for name, service in _services().items()
        if any(
            key.startswith(("MONGO_ADMIN", "MONGO_INITDB"))
            for key in service.get("environment", {})
        )
    }
    assert holders == ALERT_SERVICES


def test_the_api_receives_one_application_account_per_organisation() -> None:
    environment = _services()["api"]["environment"]
    addresses = {k: v for k, v in environment.items() if k.startswith("API_MONGO_URL_")}
    assert set(addresses) == {"API_MONGO_URL_BOREAL", "API_MONGO_URL_SEXTANT"}
    for key, address in addresses.items():
        organisation = key.removeprefix("API_MONGO_URL_").lower()
        assert address.startswith("mongodb://pulse_api:"), key
        assert address.endswith(f"@mongo:27017/pulse_{organisation}"), key


def test_the_application_starts_without_mongodb() -> None:
    for name, service in _services().items():
        if name not in ALERT_SERVICES:
            assert not ALERT_SERVICES & set(service.get("depends_on", {})), name
