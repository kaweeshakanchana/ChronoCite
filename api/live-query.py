"""Vercel Python Serverless Function for ChronoCite Live Unseen-Question Agent."""

from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.graph.bitemporal_graph import BiTemporalKnowledgeGraph
from src.resolution.live_agent import resolve_live_question

GRAPH_PATH = ROOT_DIR / "data" / "bitemporal_graph.json"
TRANSCRIPTS_DIR = ROOT_DIR / "transcripts"

_CACHED_GRAPH: Optional[BiTemporalKnowledgeGraph] = None


def _get_graph() -> BiTemporalKnowledgeGraph:
    global _CACHED_GRAPH
    if _CACHED_GRAPH is None:
        _CACHED_GRAPH = BiTemporalKnowledgeGraph.load_from_disk(GRAPH_PATH)
    return _CACHED_GRAPH


class handler(BaseHTTPRequestHandler):
    def _send_json(self, status_code: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self.send_header("Allow", "POST, OPTIONS")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        self._send_json(
            200,
            {
                "status": "ok",
                "service": "ChronoCite Live Unseen-Question Agent",
                "method": "Send a POST request with JSON body: {\"question\": \"...\", \"team\": null}",
            },
        )

    def do_POST(self) -> None:  # noqa: N802
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(content_length) if content_length > 0 else b"{}"
            req = json.loads(raw_body.decode("utf-8") or "{}")
        except Exception as exc:
            self._send_json(400, {"error": f"Invalid JSON request body: {exc}"})
            return

        question = str(req.get("question", "")).strip()
        if not question:
            self._send_json(400, {"error": "Missing required 'question' field."})
            return

        question_id = str(req.get("question_id") or "LIVE_Q01")
        team_hint = req.get("team")
        if team_hint is not None:
            team_hint = str(team_hint).strip() or None

        try:
            result = resolve_live_question(
                question_text=question,
                question_id=question_id,
                team_hint=team_hint,
                graph=_get_graph(),
                transcripts_dir=TRANSCRIPTS_DIR,
            )
            self._send_json(200, result)
        except Exception as exc:
            self._send_json(500, {"error": f"Live agent execution failed: {exc}"})
