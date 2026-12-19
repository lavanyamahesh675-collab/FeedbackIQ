"""Real Hindsight Cloud integration (Retain, Recall, Reflect) with honest audit logging.

Never simulates Hindsight Cloud success with local variables or SQLite.
When HINDSIGHT_API_KEY is missing or the cloud endpoint fails, operations are
explicitly recorded as 'local_only' or 'error' so the UI always stays truthful.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import requests

from config import Config
from models import MemoryEvent, db

logger = logging.getLogger(__name__)


class HindsightService:
    """Wrapper around Hindsight Cloud SDK / REST API."""

    def __init__(self) -> None:
        self.api_key = Config.HINDSIGHT_API_KEY
        self.base_url = Config.HINDSIGHT_BASE_URL
        self.bank_id = Config.HINDSIGHT_BANK_ID
        self._client = None
        self._sdk_available = False
        self._sdk_error = ""
        self._init_client()

    def _init_client(self) -> None:
        if not self.api_key:
            return
        try:
            from hindsight_client import Hindsight  # type: ignore

            try:
                self._client = Hindsight(base_url=self.base_url, api_key=self.api_key, timeout=30.0)
            except TypeError:
                self._client = Hindsight(base_url=self.base_url)
            self._sdk_available = True
        except Exception as exc:
            self._sdk_available = False
            self._sdk_error = str(exc)
            logger.info("hindsight-client SDK init fell back to REST mode: %s", exc)

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and self.base_url)

    def get_status(self) -> dict[str, Any]:
        counts = {
            "total": MemoryEvent.query.count(),
            "retain": MemoryEvent.query.filter_by(operation="retain").count(),
            "recall": MemoryEvent.query.filter_by(operation="recall").count(),
            "reflect": MemoryEvent.query.filter_by(operation="reflect").count(),
            "live_events": MemoryEvent.query.filter_by(status="live_hindsight").count(),
            "local_only_events": MemoryEvent.query.filter_by(status="local_only").count(),
            "error_events": MemoryEvent.query.filter_by(status="error").count(),
        }
        return {
            "configured": self.is_configured,
            "sdk_available": self._sdk_available,
            "base_url": self.base_url,
            "bank_id": self.bank_id,
            "mode": "live_hindsight" if self.is_configured else "not_configured",
            "message": (
                f"Connected configuration ready for Hindsight Cloud bank '{self.bank_id}'."
                if self.is_configured
                else "HINDSIGHT_API_KEY is not configured. Events are logged locally as 'local_only' — not sent to Hindsight Cloud."
            ),
            "counts": counts,
        }

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _log_event(
        self,
        *,
        operation: str,
        category: str,
        title: str,
        content: str,
        response_text: str,
        status: str,
        error_message: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> MemoryEvent:
        event = MemoryEvent(
            operation=operation,
            category=category,
            title=title[:180],
            content=content,
            response_text=response_text,
            status=status,
            bank_id=self.bank_id if status == "live_hindsight" else "local-audit-log",
            error_message=error_message,
            metadata_json=json.dumps(metadata or {}),
        )
        db.session.add(event)
        db.session.commit()
        return event

    # ------------------------------------------------------------------
    # RETAIN
    # ------------------------------------------------------------------
    def retain(
        self,
        *,
        content: str,
        title: str,
        category: str = "feedback_pattern",
        metadata: dict[str, Any] | None = None,
        context: str = "feedbackiq",
    ) -> dict[str, Any]:
        meta = dict(metadata or {})
        meta.setdefault("category", category)

        if not self.is_configured:
            msg = "Hindsight Cloud not configured (missing HINDSIGHT_API_KEY). Logged locally only."
            event = self._log_event(
                operation="retain",
                category=category,
                title=title,
                content=content,
                response_text=msg,
                status="local_only",
                metadata=meta,
            )
            return {
                "ok": False,
                "status": "local_only",
                "engine": "local_only",
                "message": msg,
                "event": event.to_dict(),
            }

        error_detail = ""
        # 1. Official Python SDK
        if self._client is not None:
            try:
                str_meta = {str(k): str(v) for k, v in meta.items()}
                resp = self._client.retain(
                    bank_id=self.bank_id,
                    content=content,
                    context=context,
                    metadata=str_meta,
                    tags=["feedbackiq", str(category)],
                )
                resp_text = str(getattr(resp, "message", None) or resp or "Retained in Hindsight Cloud.")
                event = self._log_event(
                    operation="retain",
                    category=category,
                    title=title,
                    content=content,
                    response_text=resp_text,
                    status="live_hindsight",
                    metadata=meta,
                )
                return {
                    "ok": True,
                    "status": "live_hindsight",
                    "engine": "hindsight_cloud",
                    "message": "Successfully retained in Hindsight Cloud.",
                    "event": event.to_dict(),
                }
            except Exception as exc:
                error_detail = f"SDK error: {exc}"
                logger.warning("Hindsight SDK retain failed, trying REST: %s", exc)

        # 2. Direct REST endpoint fallback for Hindsight Cloud
        try:
            url = f"{self.base_url}/v1/default/banks/{self.bank_id}/memories/retain"
            payload = {
                "items": [
                    {
                        "content": content,
                        "context": context,
                        "metadata": meta,
                    }
                ]
            }
            resp = requests.post(url, headers=self._headers(), json=payload, timeout=20)
            if resp.status_code in (200, 201, 202):
                resp_text = resp.text[:2000] if resp.text else "Retained in Hindsight Cloud."
                event = self._log_event(
                    operation="retain",
                    category=category,
                    title=title,
                    content=content,
                    response_text=resp_text,
                    status="live_hindsight",
                    metadata=meta,
                )
                return {
                    "ok": True,
                    "status": "live_hindsight",
                    "engine": "hindsight_cloud",
                    "message": "Successfully retained in Hindsight Cloud.",
                    "event": event.to_dict(),
                }
            error_detail = f"HTTP {resp.status_code}: {resp.text[:400]}"
        except Exception as exc:
            error_detail = f"{error_detail} | REST error: {exc}".strip(" |")

        event = self._log_event(
            operation="retain",
            category=category,
            title=title,
            content=content,
            response_text="Failed to reach Hindsight Cloud.",
            status="error",
            error_message=error_detail,
            metadata=meta,
        )
        return {
            "ok": False,
            "status": "error",
            "engine": "hindsight_error",
            "message": f"Hindsight Retain failed: {error_detail}",
            "event": event.to_dict(),
        }

    # ------------------------------------------------------------------
    # RECALL
    # ------------------------------------------------------------------
    def recall(
        self,
        *,
        query: str,
        title: str | None = None,
        category: str = "historical_lookup",
        max_results: int = 8,
    ) -> dict[str, Any]:
        log_title = title or f"Recall: {query[:90]}"

        if not self.is_configured:
            msg = "Hindsight Cloud not configured (missing HINDSIGHT_API_KEY). No live cloud memories retrieved."
            event = self._log_event(
                operation="recall",
                category=category,
                title=log_title,
                content=query,
                response_text=msg,
                status="local_only",
                metadata={"query": query, "memories_count": 0},
            )
            return {
                "ok": False,
                "status": "local_only",
                "engine": "local_only",
                "memories": [],
                "message": msg,
                "event": event.to_dict(),
            }

        error_detail = ""
        # 1. Official Python SDK
        if self._client is not None:
            try:
                res = self._client.recall(bank_id=self.bank_id, query=query)
                raw_results = getattr(res, "results", None) or (res.get("results") if isinstance(res, dict) else []) or []
                memories = []
                for item in list(raw_results)[:max_results]:
                    text = getattr(item, "text", None) or (item.get("text") if isinstance(item, dict) else str(item))
                    mem_type = getattr(item, "type", None) or (item.get("type") if isinstance(item, dict) else "memory")
                    memories.append({"text": str(text), "type": str(mem_type)})
                summary = "\n".join(f"- [{m['type']}] {m['text']}" for m in memories) or "No matching memories found in bank."
                event = self._log_event(
                    operation="recall",
                    category=category,
                    title=log_title,
                    content=query,
                    response_text=summary,
                    status="live_hindsight",
                    metadata={"query": query, "memories_count": len(memories)},
                )
                return {
                    "ok": True,
                    "status": "live_hindsight",
                    "engine": "hindsight_cloud",
                    "memories": memories,
                    "message": f"Retrieved {len(memories)} memories from Hindsight Cloud.",
                    "event": event.to_dict(),
                }
            except Exception as exc:
                error_detail = f"SDK error: {exc}"
                logger.warning("Hindsight SDK recall failed, trying REST: %s", exc)

        # 2. Direct REST endpoint
        try:
            url = f"{self.base_url}/v1/default/banks/{self.bank_id}/memories/recall"
            payload = {"query": query}
            resp = requests.post(url, headers=self._headers(), json=payload, timeout=20)
            if resp.status_code == 200:
                data = resp.json() if resp.text else {}
                raw_results = data.get("results", []) if isinstance(data, dict) else []
                memories = []
                for item in raw_results[:max_results]:
                    if isinstance(item, dict):
                        memories.append(
                            {
                                "text": str(item.get("text") or item.get("content") or item),
                                "type": str(item.get("type") or "memory"),
                            }
                        )
                    else:
                        memories.append({"text": str(item), "type": "memory"})
                summary = "\n".join(f"- [{m['type']}] {m['text']}" for m in memories) or "No matching memories found in bank."
                event = self._log_event(
                    operation="recall",
                    category=category,
                    title=log_title,
                    content=query,
                    response_text=summary,
                    status="live_hindsight",
                    metadata={"query": query, "memories_count": len(memories)},
                )
                return {
                    "ok": True,
                    "status": "live_hindsight",
                    "engine": "hindsight_cloud",
                    "memories": memories,
                    "message": f"Retrieved {len(memories)} memories from Hindsight Cloud.",
                    "event": event.to_dict(),
                }
            error_detail = f"HTTP {resp.status_code}: {resp.text[:400]}"
        except Exception as exc:
            error_detail = f"{error_detail} | REST error: {exc}".strip(" |")

        event = self._log_event(
            operation="recall",
            category=category,
            title=log_title,
            content=query,
            response_text="Failed to retrieve memories from Hindsight Cloud.",
            status="error",
            error_message=error_detail,
            metadata={"query": query, "memories_count": 0},
        )
        return {
            "ok": False,
            "status": "error",
            "engine": "hindsight_error",
            "memories": [],
            "message": f"Hindsight Recall failed: {error_detail}",
            "event": event.to_dict(),
        }

    # ------------------------------------------------------------------
    # REFLECT
    # ------------------------------------------------------------------
    def reflect(
        self,
        *,
        query: str,
        title: str | None = None,
        category: str = "improvement_evaluation",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        log_title = title or f"Reflect: {query[:90]}"

        if not self.is_configured:
            msg = "Hindsight Cloud not configured (missing HINDSIGHT_API_KEY). Live cloud reflection unavailable."
            event = self._log_event(
                operation="reflect",
                category=category,
                title=log_title,
                content=query,
                response_text=msg,
                status="local_only",
                metadata=metadata or {},
            )
            return {
                "ok": False,
                "status": "local_only",
                "engine": "local_only",
                "text": "",
                "message": msg,
                "event": event.to_dict(),
            }

        error_detail = ""
        # 1. Official Python SDK
        if self._client is not None:
            try:
                res = self._client.reflect(bank_id=self.bank_id, query=query)
                text = str(getattr(res, "text", None) or (res.get("text") if isinstance(res, dict) else res))
                event = self._log_event(
                    operation="reflect",
                    category=category,
                    title=log_title,
                    content=query,
                    response_text=text,
                    status="live_hindsight",
                    metadata=metadata or {},
                )
                return {
                    "ok": True,
                    "status": "live_hindsight",
                    "engine": "hindsight_cloud",
                    "text": text,
                    "message": "Reflection synthesized by Hindsight Cloud.",
                    "event": event.to_dict(),
                }
            except Exception as exc:
                error_detail = f"SDK error: {exc}"
                logger.warning("Hindsight SDK reflect failed, trying REST: %s", exc)

        # 2. Direct REST endpoint
        try:
            url = f"{self.base_url}/v1/default/banks/{self.bank_id}/memories/reflect"
            payload = {"query": query}
            resp = requests.post(url, headers=self._headers(), json=payload, timeout=30)
            if resp.status_code == 200:
                data = resp.json() if resp.text else {}
                text = str(data.get("text") or data.get("response") or resp.text) if isinstance(data, dict) else str(resp.text)
                event = self._log_event(
                    operation="reflect",
                    category=category,
                    title=log_title,
                    content=query,
                    response_text=text,
                    status="live_hindsight",
                    metadata=metadata or {},
                )
                return {
                    "ok": True,
                    "status": "live_hindsight",
                    "engine": "hindsight_cloud",
                    "text": text,
                    "message": "Reflection synthesized by Hindsight Cloud.",
                    "event": event.to_dict(),
                }
            error_detail = f"HTTP {resp.status_code}: {resp.text[:400]}"
        except Exception as exc:
            error_detail = f"{error_detail} | REST error: {exc}".strip(" |")

        event = self._log_event(
            operation="reflect",
            category=category,
            title=log_title,
            content=query,
            response_text="Failed to synthesize reflection in Hindsight Cloud.",
            status="error",
            error_message=error_detail,
            metadata=metadata or {},
        )
        return {
            "ok": False,
            "status": "error",
            "engine": "hindsight_error",
            "text": "",
            "message": f"Hindsight Reflect failed: {error_detail}",
            "event": event.to_dict(),
        }


_singleton: HindsightService | None = None


def get_hindsight_service() -> HindsightService:
    global _singleton
    if _singleton is None:
        _singleton = HindsightService()
    return _singleton
