"""Model registry management with provenance, SHA-256 verification, and promotion gates."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VALID_STATUSES = frozenset({
    "legacy_unvalidated",
    "experimental",
    "evaluated_synthetic",
    "evaluated_real_world",
    "approved",
    "retired",
    "unavailable",
})

DEFAULT_REGISTRY_PATH = Path(__file__).resolve().parents[1] / "models" / "model_registry.json"


def load_registry(registry_path: Path = DEFAULT_REGISTRY_PATH) -> dict[str, Any]:
    if not registry_path.is_file():
        return {}
    return json.loads(registry_path.read_text(encoding="utf-8"))


def save_registry(registry: dict[str, Any], registry_path: Path = DEFAULT_REGISTRY_PATH) -> None:
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    registry_path.write_text(json.dumps(registry, indent=2) + "\n", encoding="utf-8")


def register_experimental_model(
    model_key: str,
    version: str,
    *,
    artifact_path: str,
    sha256: str,
    algorithm: str,
    feature_schema_version: str,
    dataset_fingerprint: str,
    dataset_provenance: str,
    training_config: dict[str, Any],
    evaluation_report: dict[str, Any],
    registry_path: Path = DEFAULT_REGISTRY_PATH,
) -> dict[str, Any]:
    """Register an experimental model version without promoting it to production."""
    if not sha256 or not evaluation_report.get("metrics"):
        raise ValueError("Cannot register model without SHA-256 checksum and evaluation metrics.")

    eval_status = evaluation_report.get("evaluation_status", "evaluated_synthetic")
    if eval_status not in VALID_STATUSES:
        eval_status = "experimental"

    registry = load_registry(registry_path)
    entry = registry.setdefault(model_key, {"active_version": None, "versions": {}})
    entry.setdefault("versions", {})[version] = {
        "path": artifact_path,
        "sha256": sha256,
        "algorithm": algorithm,
        "feature_schema_version": feature_schema_version,
        "dataset_fingerprint": dataset_fingerprint,
        "dataset_provenance": dataset_provenance,
        "training_configuration": training_config,
        "evaluation_metrics": evaluation_report["metrics"],
        "evaluation_status": eval_status,
        "status": eval_status,
        "dependency_versions": evaluation_report.get("dependency_versions", {}),
        "limitations": evaluation_report.get("limitations", ""),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "active": False,
    }
    save_registry(registry, registry_path)
    return entry["versions"][version]


def promote_model(
    model_key: str,
    version: str,
    *,
    explicit_approval: bool = False,
    registry_path: Path = DEFAULT_REGISTRY_PATH,
) -> dict[str, Any]:
    """Promote a model version only if explicitly approved AND evaluated on real-world data."""
    if not explicit_approval:
        raise PermissionError("Model promotion requires explicit_approval=True.")

    registry = load_registry(registry_path)
    model_entry = registry.get(model_key)
    if not model_entry or version not in model_entry.get("versions", {}):
        raise KeyError(f"Model {model_key}:{version} not found in registry.")

    ver_meta = model_entry["versions"][version]
    if ver_meta.get("evaluation_status") != "evaluated_real_world":
        raise ValueError(
            f"Refusing promotion of {model_key}:{version}: "
            f"evaluation_status is '{ver_meta.get('evaluation_status')}', "
            "and synthetic evaluation alone does not qualify for production approval."
        )

    for v_name, v_data in model_entry["versions"].items():
        v_data["active"] = (v_name == version)
    ver_meta["status"] = "approved"
    model_entry["active_version"] = version
    save_registry(registry, registry_path)
    return ver_meta
