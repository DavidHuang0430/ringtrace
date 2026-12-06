"""REST client for the local open-source Meko server. Never prints or writes the token."""

from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_BASE = "http://127.0.0.1:7777"
DEFAULT_DATA_DIR = "/workspace/contextcon/meko-data"


class MekoError(RuntimeError):
    pass


def data_dir() -> str:
    return os.environ.get("MEKO_HOME", DEFAULT_DATA_DIR)


def _token() -> str:
    env = os.environ.get("MEKO_TOKEN", "").strip()
    if env:
        return env
    cmd = ["meko", "token", "--data-dir", data_dir()]
    out = subprocess.check_output(cmd, text=True).strip()
    lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
    if not lines:
        raise MekoError("meko token returned no token")
    return lines[-1]


def ensure_meko(timeout: float = 45.0) -> None:
    """Start the local Meko server if it is not already serving."""
    if _healthy():
        return
    path = data_dir()
    Path(path).mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["MEKO_HOME"] = path
    env["PATH"] = os.path.expanduser("~/.local/bin") + ":" + env.get("PATH", "")
    subprocess.check_call(["meko", "start", "--data-dir", path], env=env)
    deadline = time.time() + timeout
    while time.time() < deadline:
        if _healthy():
            return
        time.sleep(0.4)
    raise MekoError(f"Meko did not become ready at {DEFAULT_BASE} within {timeout}s")


def _healthy() -> bool:
    try:
        with urllib.request.urlopen(DEFAULT_BASE + "/healthz", timeout=2) as resp:
            return 200 <= resp.status < 300
    except Exception:
        return False


@dataclass
class MemoryHit:
    id: str
    text: str
    score: float
    agent_id: str
    source: str


class MekoClient:
    def __init__(self, base: str = DEFAULT_BASE) -> None:
        self.base = base.rstrip("/")
        self._token = _token()

    def request(self, method: str, path: str, body: dict[str, Any] | None = None, timeout: float = 60.0) -> Any:
        data = None if body is None else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            self.base + "/api/v1" + path,
            data=data,
            method=method,
            headers={
                "Authorization": f"Bearer {self._token}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                if not raw:
                    return None
                payload = json.loads(raw)
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            try:
                payload = json.loads(raw)
            except Exception:
                payload = {"error": {"message": raw.decode("utf-8", "replace")[:400]}}
            raise MekoError(f"{method} {path} -> {exc.code}: {payload.get('error') or payload}") from exc
        if isinstance(payload, dict) and payload.get("error"):
            raise MekoError(f"{method} {path}: {payload['error']}")
        if isinstance(payload, dict) and "data" in payload:
            return payload["data"]
        return payload

    def list_datapacks(self) -> list[dict[str, Any]]:
        data = self.request("GET", "/datapacks")
        if isinstance(data, list):
            return data
        return data.get("data") or data or []

    def datapack_by_name(self, name: str) -> dict[str, Any] | None:
        for pack in self.list_datapacks():
            if pack.get("datapack_name") == name or pack.get("name") == name:
                return pack
        return None

    def create_datapack(self, name: str, description: str = "") -> dict[str, Any]:
        body: dict[str, Any] = {"name": name}
        if description:
            body["description"] = description
        return self.request("POST", "/datapacks", body)

    def delete_datapack(self, datapack_id: str) -> None:
        self.request("DELETE", f"/datapacks/{datapack_id}")

    def ensure_datapack(self, name: str, description: str, reset: bool = False) -> str:
        existing = self.datapack_by_name(name)
        if existing and reset:
            self.delete_datapack(existing["datapack_id"])
            existing = None
        if existing:
            return existing["datapack_id"]
        created = self.create_datapack(name, description)
        return created["datapack_id"]

    def memory_add(
        self,
        datapack_id: str,
        text: str,
        agent_id: str,
        conversation_id: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"text": text, "agent_id": agent_id}
        if conversation_id:
            body["conversation_id"] = conversation_id
        return self.request("POST", f"/datapacks/{datapack_id}/memories", body)

    def search(
        self,
        datapack_id: str,
        query: str,
        agent_id: str,
        limit: int = 8,
        force_source: str | None = None,
        conversation_id: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"query": query, "limit": limit, "agent_id": agent_id}
        if force_source:
            body["force_source"] = force_source
        if conversation_id:
            body["conversation_id"] = conversation_id
        return self.request("POST", f"/datapacks/{datapack_id}/search", body)

    def parse_hits(self, search_data: dict[str, Any], query: str, min_score: float = 0.18) -> list[MemoryHit]:
        results = search_data.get("results") or search_data
        hits: list[MemoryHit] = []
        q = query.lower()

        def keep(text: str, score: float) -> bool:
            if score >= min_score:
                return True
            # Keep a lower-score hit when the query still names the same identifiers.
            return any(token in text.lower() for token in _identifier_tokens(q) if len(token) >= 8)

        memories = results.get("memory") or []
        for row in memories:
            text = row.get("memory") or row.get("text") or ""
            score = float(row.get("score") or row.get("raw_similarity_score") or 0.0)
            if not text or not keep(text, score):
                continue
            hits.append(
                MemoryHit(
                    id=str(row.get("id") or ""),
                    text=text,
                    score=score,
                    agent_id=str(row.get("agent_id") or ""),
                    source="memory",
                )
            )

        kb = results.get("knowledge_base") or []
        if isinstance(kb, dict):
            kb = kb.get("hits") or kb.get("results") or []
        for row in kb:
            text = row.get("text") or row.get("content") or row.get("chunk") or ""
            score = float(row.get("score") or 0.0)
            if text and (score >= min_score or keep(text, score)):
                hits.append(
                    MemoryHit(
                        id=str(row.get("id") or row.get("document_id") or ""),
                        text=text,
                        score=score,
                        agent_id="",
                        source="knowledge_base",
                    )
                )

        conv = results.get("conversation")
        conv_hits: list[Any] = []
        if isinstance(conv, dict):
            conv_hits = conv.get("hits") or []
        elif isinstance(conv, list):
            conv_hits = conv
        for row in conv_hits:
            text = row.get("text") or row.get("content") or row.get("message") or ""
            score = float(row.get("score") or 0.0)
            if text and (score >= min_score or keep(text, score)):
                hits.append(
                    MemoryHit(
                        id=str(row.get("id") or ""),
                        text=text,
                        score=score,
                        agent_id=str(row.get("agent_id") or ""),
                        source="conversation",
                    )
                )
        hits.sort(key=lambda h: h.score, reverse=True)
        return hits

    def recent_calls(self, limit: int = 200) -> list[dict[str, Any]]:
        data = self.request("GET", f"/calls?limit={min(max(limit, 1), 200)}")
        if isinstance(data, dict):
            return data.get("calls") or []
        return data or []

    def usage(self, datapack_id: str) -> dict[str, Any]:
        return self.request("GET", f"/datapacks/{datapack_id}/usage") or {}

    def upload_knowledge(self, datapack_name: str, path: str) -> None:
        env = os.environ.copy()
        env["MEKO_HOME"] = data_dir()
        env["PATH"] = os.path.expanduser("~/.local/bin") + ":" + env.get("PATH", "")
        subprocess.check_call(
            ["meko-cli", "upload", "--data-dir", data_dir(), "--datapack", datapack_name, path],
            env=env,
        )


def _identifier_tokens(query_lower: str) -> list[str]:
    out: list[str] = []
    for raw in query_lower.replace(",", " ").replace(";", " ").split():
        tok = raw.strip().lower()
        if tok.startswith("account=") or tok.startswith("wallet=") or tok.startswith("pattern="):
            tok = tok.split("=", 1)[1]
        if len(tok) >= 8:
            out.append(tok)
    return out
