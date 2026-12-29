import os
from dataclasses import dataclass
from pathlib import Path


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def _bool(name: str, default: bool) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class Settings:
    auth_mode: str
    forge_app_id: str
    jwks_url: str
    port: int
    data_dir: Path
    agent_name: str
    read_work_item: bool
    tenant_setup_required: bool
    demo_delay_seconds: float

    @property
    def app_ari(self) -> str:
        return f"ari:cloud:ecosystem::app/{self.forge_app_id}"


def load_settings() -> Settings:
    _load_dotenv(Path(os.environ.get("AGENT_ENV_FILE", ".env")))
    auth_mode = os.environ.get("AUTH_MODE", "fit").strip().lower()
    if auth_mode not in ("fit", "none"):
        raise SystemExit("AUTH_MODE must be 'fit' or 'none'")
    app_id = os.environ.get("FORGE_APP_ID", "").strip().removeprefix("ari:cloud:ecosystem::app/")
    if auth_mode == "fit" and not app_id:
        raise SystemExit("AUTH_MODE=fit needs FORGE_APP_ID (the UUID in forge-app/manifest.yml app.id)")
    return Settings(
        auth_mode=auth_mode,
        forge_app_id=app_id,
        jwks_url=os.environ.get("FORGE_JWKS_URL", "https://forge.cdn.prod.atlassian-dev.net/.well-known/jwks.json"),
        port=int(os.environ.get("PORT", "8080")),
        data_dir=Path(os.environ.get("DATA_DIR", "./data")),
        agent_name=os.environ.get("AGENT_NAME", "Remote agent"),
        read_work_item=_bool("READ_WORK_ITEM", True),
        tenant_setup_required=_bool("TENANT_SETUP_REQUIRED", False),
        demo_delay_seconds=float(os.environ.get("DEMO_DELAY_SECONDS", "2")),
    )
