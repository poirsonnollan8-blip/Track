from __future__ import annotations

from dataclasses import dataclass, asdict, field
from datetime import datetime, timedelta, timezone
import base64
import json
from pathlib import Path
from typing import Dict, List, Optional
from uuid import uuid4


VALID_STATUSES = {"ouvert", "en_cours", "clos"}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Officer:
    officer_id: str
    name: str


@dataclass
class Case:
    case_id: str
    title: str
    description: str
    status: str = "ouvert"
    assigned_officer: Optional[Officer] = None
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)
    notes: List[Dict[str, str]] = field(default_factory=list)


@dataclass
class AuditEvent:
    timestamp: str
    action: str
    case_id: Optional[str]
    details: Dict[str, str]


class TrackingSystem:
    def __init__(self, storage_path: Path):
        self.storage_path = storage_path
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.storage_path.exists():
            self._save({"cases": {}, "audit_log": []})

    def _load(self) -> Dict:
        with self.storage_path.open("r", encoding="utf-8") as file:
            return json.load(file)

    def _save(self, data: Dict) -> None:
        with self.storage_path.open("w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)

    def init_store(self) -> None:
        self._save({"cases": {}, "audit_log": []})

    def add_case(self, title: str, description: str) -> str:
        data = self._load()
        case_id = f"CAS-{uuid4().hex[:8].upper()}"
        case = Case(case_id=case_id, title=title, description=description)
        data["cases"][case_id] = self._serialize_case(case)
        self._append_audit(data, "create_case", case_id, {"title": title})
        self._save(data)
        return case_id

    def assign_officer(self, case_id: str, officer_id: str, officer_name: str) -> None:
        data = self._load()
        case = self._require_case(data, case_id)
        case["assigned_officer"] = {"officer_id": officer_id, "name": officer_name}
        case["updated_at"] = utc_now_iso()
        self._append_audit(
            data,
            "assign_officer",
            case_id,
            {"officer_id": officer_id, "officer_name": officer_name},
        )
        self._save(data)

    def update_status(self, case_id: str, status: str) -> None:
        if status not in VALID_STATUSES:
            raise ValueError(f"Statut invalide: {status}")
        data = self._load()
        case = self._require_case(data, case_id)
        old_status = case["status"]
        case["status"] = status
        case["updated_at"] = utc_now_iso()
        self._append_audit(
            data,
            "update_status",
            case_id,
            {"old_status": old_status, "new_status": status},
        )
        self._save(data)

    def add_note(self, case_id: str, note: str) -> None:
        data = self._load()
        case = self._require_case(data, case_id)
        case["notes"].append({"timestamp": utc_now_iso(), "text": note})
        case["updated_at"] = utc_now_iso()
        self._append_audit(data, "add_note", case_id, {"note": note})
        self._save(data)

    def list_cases(self) -> List[Dict]:
        data = self._load()
        return list(data["cases"].values())

    def audit_log(self) -> List[Dict]:
        data = self._load()
        return data["audit_log"]

    def create_share_link(self, case_id: str, recipient: str, expires_hours: int = 24) -> str:
        if expires_hours <= 0:
            raise ValueError("La durée d'expiration doit être supérieure à 0.")

        data = self._load()
        case = self._require_case(data, case_id)

        payload = {
            "type": "case_share",
            "recipient": recipient,
            "expires_at": (datetime.now(timezone.utc) + timedelta(hours=expires_hours)).isoformat(),
            "case": case,
        }
        token_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        link = f"track://share/{base64.urlsafe_b64encode(token_bytes).decode('utf-8')}"

        self._append_audit(
            data,
            "create_share_link",
            case_id,
            {"recipient": recipient, "expires_hours": str(expires_hours)},
        )
        self._save(data)
        return link

    def import_shared_case(self, link: str) -> str:
        prefix = "track://share/"
        if not link.startswith(prefix):
            raise ValueError("Lien invalide.")

        encoded = link[len(prefix) :]
        try:
            payload = json.loads(base64.urlsafe_b64decode(encoded.encode("utf-8")).decode("utf-8"))
        except Exception as exc:
            raise ValueError("Lien illisible.") from exc

        expires_at = datetime.fromisoformat(payload["expires_at"])
        if datetime.now(timezone.utc) > expires_at:
            raise ValueError("Le lien de partage a expiré.")

        incoming_case = payload["case"]
        data = self._load()
        imported_case_id = f"CAS-{uuid4().hex[:8].upper()}"
        incoming_case["case_id"] = imported_case_id
        incoming_case["updated_at"] = utc_now_iso()
        data["cases"][imported_case_id] = incoming_case

        self._append_audit(
            data,
            "import_shared_case",
            imported_case_id,
            {"recipient": payload.get("recipient", "inconnu")},
        )
        self._save(data)
        return imported_case_id

    def _require_case(self, data: Dict, case_id: str) -> Dict:
        case = data["cases"].get(case_id)
        if not case:
            raise KeyError(f"Dossier introuvable: {case_id}")
        return case

    def _append_audit(self, data: Dict, action: str, case_id: Optional[str], details: Dict[str, str]) -> None:
        event = AuditEvent(timestamp=utc_now_iso(), action=action, case_id=case_id, details=details)
        data["audit_log"].append(asdict(event))

    @staticmethod
    def _serialize_case(case: Case) -> Dict:
        payload = asdict(case)
        if case.assigned_officer is None:
            payload["assigned_officer"] = None
        return payload
