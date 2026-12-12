"""Giao diện web: python -m legalrag.web [--port 8000] [--no-embedding] [--host 127.0.0.1]

Chỉ mở trên máy này (127.0.0.1) và không lưu câu hỏi. Cần LM Studio để trả lời.
Trong Docker phải nghe ở 0.0.0.0; docker-compose.yml chỉ mở cổng ra 127.0.0.1 của máy chủ.
"""
import argparse
import datetime
import sys
import threading
import urllib.request
from dataclasses import replace
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import case, compare, llm, qa, summary
from .ingest import versions
from .ingest.__main__ import load
from .retrieval import graph

STATIC = Path(__file__).parent / "static"
MAX_INDEXES = 3      # máy ít RAM


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    date: datetime.date | None = None


class SummaryRequest(BaseModel):
    node: str = Field(min_length=3, max_length=80)     # mã văn bản (tt-50-2024) hoặc mã điều (tt-50-2024/d8)
    date: datetime.date | None = None


class CaseRequest(BaseModel):
    description: str = Field(min_length=10, max_length=1500)
    date: datetime.date | None = None


class Library:
    """Giữ các kho tìm kiếm đã dựng. Hai ngày không có thay đổi luật ở giữa dùng chung một kho."""

    def __init__(self, use_embedding=True):
        self.use_embedding = use_embedding
        self.cfg, self.docs = load()
        self.changes = sorted({d for p in self.docs.values() for n in p.nodes
                               for d in (n.valid_from, n.valid_to) if d})
        self.cache, self.lock = {}, threading.Lock()

    def period(self, date: str) -> str:
        return max((d for d in self.changes if d <= date), default=date)

    def index(self, date: str) -> qa.Index:
        key = self.period(date)
        with self.lock:
            if key not in self.cache:
                while len(self.cache) >= MAX_INDEXES:
                    self.cache.pop(next(iter(self.cache)))
                try:
                    self.cache[key] = qa.Index(key, use_embedding=self.use_embedding)
                except (OSError, MemoryError) as e:      # lỗi 1455: thiếu bộ nhớ, hoặc chưa tải mô hình
                    if not self.use_embedding:
                        raise
                    print(f"CẢNH BÁO: không nạp được embedding, chuyển sang tìm theo từ khóa ({e})", file=sys.stderr)
                    self.use_embedding = False
                    self.cache[key] = qa.Index(key, use_embedding=False)
            return self.cache[key]


def _today() -> str:
    return datetime.date.today().isoformat()


def _source(s: qa.Source, lib: Library, date: str) -> dict:
    cites = [{"node": n.id, "citation": versions.citation(lib.docs[doc].nodes, n, lib.cfg[doc]["name"])}
             for doc, n in graph.cited(lib.cfg, lib.docs, s.node, date)]
    return {"node": s.node, "citation": s.citation, "note": s.note, "cites": cites,
            "lines": [{"text": l, "hot": hot} for l, hot in qa.passages(s)]}


def create_app(library=None, chat=None) -> FastAPI:
    lib = library or Library()
    chat = chat or llm.chat
    one_at_a_time = threading.Lock()                     # LM Studio trên máy này chỉ kham được một câu mỗi lúc
    app = FastAPI(title="LegalRAG", docs_url="/api/docs", redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    def index_at(date: str) -> qa.Index:
        try:
            return lib.index(date)
        except ValueError as e:
            raise HTTPException(404, f"Kho không có văn bản nào còn hiệu lực ngày {date}.") from e

    @app.get("/")
    def home():
        return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})

    @app.get("/api/status")
    def status():
        try:
            urllib.request.urlopen(llm.CFG["base_url"] + "/models", timeout=2).close()
            ok = True
        except OSError:
            ok = False
        return {"llm": ok, "model": llm.CFG["model"], "embedding": lib.use_embedding, "today": _today()}

    @app.get("/api/documents")
    def documents(date: datetime.date | None = None):
        day = date.isoformat() if date else _today()
        return [{"id": k, "name": c["name"], "number": c["number"], "valid_from": c["valid_from"], "valid_to": c["valid_to"],
                 "amends": c.get("amends"), "milestones": compare.milestones(lib.docs, k),
                 "in_force": c["valid_from"] <= day and (not c["valid_to"] or day < c["valid_to"])}
                for k, c in lib.cfg.items()]

    @app.post("/api/ask")
    def ask(r: AskRequest):
        question, day = " ".join(r.question.split()), r.date.isoformat() if r.date else _today()
        if len(question) < 3:
            raise HTTPException(422, "Câu hỏi quá ngắn.")
        index = index_at(day)
        try:
            with one_at_a_time:
                a = qa.ask(index, question, chat=chat)
        except llm.LLMError as e:
            raise HTTPException(503, str(e)) from e
        return {"question": a.question, "date": day, "refused": a.refused, "summary": "" if a.refused else a.text,
                "blocked": qa.guard.MESSAGES.get(a.blocked, ""), "masked": a.masked,
                "reason": "" if a.reason == qa.NO_BASIS or a.blocked else a.reason, "sources": [_source(s, lib, day) for s in a.sources],
                "related": [_source(s, lib, day) for s in a.retrieved[:qa.RELATED]] if a.refused else [],
                "refusal": qa.REFUSAL, "disclaimer": qa.DISCLAIMER}

    @app.get("/api/outline")
    def outline(doc: str, date: datetime.date | None = None):
        """Mục lục văn bản tại một ngày: chương và tên điều, không dùng AI."""
        day = date.isoformat() if date else _today()
        if doc not in lib.cfg:
            raise HTTPException(404, "Không có văn bản này trong kho.")
        return {"name": lib.cfg[doc]["name"], "date": day, "parts": summary.outline(lib.cfg, lib.docs, doc, day)}

    @app.post("/api/summary")
    def summarize(r: SummaryRequest):
        day = r.date.isoformat() if r.date else _today()
        try:
            with one_at_a_time:
                if r.node in lib.cfg:
                    s = summary.document(lib.cfg, lib.docs, r.node, day, chat=chat)
                else:
                    s = summary.article(lib.cfg, lib.docs, r.node, day, chat=chat)
        except ValueError as e:
            raise HTTPException(404, str(e)) from e
        except llm.LLMError as e:
            raise HTTPException(503, str(e)) from e
        out = {"node": s.node, "citation": s.citation, "date": day, "overview": s.overview, "disclaimer": qa.DISCLAIMER,
               "items": [{"node": i.node, "citation": i.citation, "ai": i.ai, "lead": i.lead} for i in s.items]}
        if r.node in lib.cfg:
            out["parts"] = summary.outline(lib.cfg, lib.docs, r.node, day)
            out["items"] = []
        else:
            node = next(n for n in lib.docs[r.node.split("/")[0]].nodes if n.id == r.node)
            out["title"] = node.title
        return out

    @app.post("/api/case")
    def analyze(r: CaseRequest):
        description, day = " ".join(r.description.split()), r.date.isoformat() if r.date else _today()
        index = index_at(day)
        try:
            with one_at_a_time:
                c = case.analyze(index, description, chat=chat)
        except llm.LLMError as e:
            raise HTTPException(503, str(e)) from e
        return {"description": c.description, "date": day, "blocked": qa.guard.MESSAGES.get(c.blocked, ""), "masked": c.masked,
                "findings": [{"source": _source(f.source, lib, day), "duty": f.duty, "lead": f.lead, "conditions": f.conditions}
                             for f in c.findings], "disclaimer": qa.DISCLAIMER}

    @app.get("/api/article")
    def article(node: str, date: datetime.date | None = None, exact: bool = False):
        """Toàn văn điều hoặc phụ lục chứa một khoản, tại một ngày; exact: chỉ đúng điều khoản đó."""
        day = date.isoformat() if date else _today()
        doc = lib.docs.get(node.split("/")[0])
        by_id = {n.id: n for n in doc.nodes} if doc else {}
        n = by_id.get(node)
        while n and not exact and n.type not in ("dieu", "phu_luc") and n.parent in by_id:
            n = by_id[n.parent]
        if not n or not versions.in_force(n, day):
            raise HTTPException(404, "Không có điều khoản này tại ngày đã chọn.")
        return {"citation": versions.citation(doc.nodes, n, lib.cfg[node.split("/")[0]]["name"]),
                "lines": versions.render(doc.nodes, n.id, day).split("\n")}

    @app.get("/api/compare")
    def compare_versions(doc: str, old: datetime.date, new: datetime.date):
        """Điều, khoản, phụ lục của một văn bản khác nhau giữa hai ngày."""
        if doc not in lib.cfg:
            raise HTTPException(404, "Không có văn bản này trong kho.")
        try:
            changes = compare.diff(lib.cfg, lib.docs, doc, old.isoformat(), new.isoformat())
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        return {"name": lib.cfg[doc]["name"], "old": old.isoformat(), "new": new.isoformat(), "changes": changes}

    @app.get("/api/pairs")
    def article_pairs(old: str, new: str):
        """Điều tương ứng giữa hai văn bản khác nhau, ghép theo tên điều."""
        if old not in lib.cfg or new not in lib.cfg or old == new:
            raise HTTPException(404, "Cần hai văn bản khác nhau trong kho.")

        def cite(side):
            if not side:
                return None
            key = side["node"].split("/")[0]
            node = next(n for n in lib.docs[key].nodes if n.id == side["node"])
            return {**side, "citation": versions.citation(lib.docs[key].nodes, node, lib.cfg[key]["name"])}
        return {"old": lib.cfg[old]["name"], "new": lib.cfg[new]["name"],
                "pairs": [{**p, "old": cite(p["old"]), "new": cite(p["new"])} for p in compare.pairs(lib.cfg, lib.docs, old, new)]}

    return app


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--no-embedding", action="store_true", help="chỉ tìm theo từ khóa, khi máy thiếu bộ nhớ")
    p.add_argument("--host", default="127.0.0.1", help="0.0.0.0 khi chạy trong Docker")
    a = p.parse_args()
    import uvicorn
    lib = Library(use_embedding=not a.no_embedding)
    print("Đang dựng kho tìm kiếm...", flush=True)
    lib.index(_today()).search("khởi động")
    print(f"Mở trình duyệt tại http://127.0.0.1:{a.port}  (Ctrl+C để dừng)", flush=True)
    uvicorn.run(create_app(lib), host=a.host, port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
