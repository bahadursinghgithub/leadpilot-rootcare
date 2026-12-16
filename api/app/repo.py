"""Storage. MemoryRepo (no database) and PgRepo (Supabase Postgres) have identical methods."""

from __future__ import annotations

import copy
import json
from dataclasses import fields
from datetime import datetime
from typing import Any, Protocol

from .models import Chunk, Lead, LLMCall, Message, Order
from .rag import cosine


class Repo(Protocol):
    def create_lead(self, lead: Lead) -> Lead: ...
    def get_lead(self, lead_id: str) -> Lead | None: ...
    def find_lead(self, *, phone: str | None = None, email: str | None = None,
                  session_id: str | None = None) -> Lead | None: ...
    def update_lead(self, lead: Lead) -> Lead: ...
    def delete_lead(self, lead_id: str) -> None: ...
    def list_leads(self, demo: bool | None = None) -> list[Lead]: ...
    def add_message(self, msg: Message) -> None: ...
    def get_messages(self, lead_id: str, limit: int | None = None) -> list[Message]: ...
    def log_llm_call(self, call: LLMCall) -> None: ...
    def list_llm_calls(self) -> list[LLMCall]: ...
    def add_order(self, order: Order) -> Order: ...
    def find_order(self, payment_id: str) -> Order | None: ...
    def list_orders(self) -> list[Order]: ...
    def replace_chunks(self, chunks: list[Chunk]) -> None: ...
    def search_chunks(self, embedding: list[float], k: int = 4) -> list[tuple[str, float]]: ...
    def count_chunks(self) -> int: ...


class MemoryRepo:
    """Keeps everything in Python dicts. Data is lost on restart. Good for demos and tests."""

    def __init__(self) -> None:
        self.leads: dict[str, Lead] = {}
        self.messages: list[Message] = []
        self.llm_calls: list[LLMCall] = []
        self.orders: list[Order] = []
        self.chunks: list[Chunk] = []

    def create_lead(self, lead: Lead) -> Lead:
        self.leads[lead.id] = copy.deepcopy(lead)
        return lead

    def get_lead(self, lead_id: str) -> Lead | None:
        lead = self.leads.get(lead_id)
        return copy.deepcopy(lead) if lead else None

    def find_lead(self, *, phone=None, email=None, session_id=None) -> Lead | None:
        for lead in self.leads.values():
            if (phone and lead.phone == phone) or (email and lead.email == email) or (
                session_id and lead.session_id == session_id
            ):
                return copy.deepcopy(lead)
        return None

    def update_lead(self, lead: Lead) -> Lead:
        self.leads[lead.id] = copy.deepcopy(lead)
        return lead

    def delete_lead(self, lead_id: str) -> None:
        self.leads.pop(lead_id, None)
        self.messages = [m for m in self.messages if m.lead_id != lead_id]

    def list_leads(self, demo: bool | None = None) -> list[Lead]:
        leads = [copy.deepcopy(l) for l in self.leads.values() if demo is None or l.is_demo == demo]
        return sorted(leads, key=lambda l: l.updated_at, reverse=True)

    def add_message(self, msg: Message) -> None:
        self.messages.append(msg)

    def get_messages(self, lead_id: str, limit: int | None = None) -> list[Message]:
        msgs = [m for m in self.messages if m.lead_id == lead_id]
        return msgs[-limit:] if limit else msgs

    def log_llm_call(self, call: LLMCall) -> None:
        self.llm_calls.append(call)

    def list_llm_calls(self) -> list[LLMCall]:
        return list(self.llm_calls)

    def add_order(self, order: Order) -> Order:
        self.orders.append(order)
        return order

    def find_order(self, payment_id: str) -> Order | None:
        return next((o for o in self.orders if o.payment_id == payment_id), None)

    def list_orders(self) -> list[Order]:
        return list(self.orders)

    def replace_chunks(self, chunks: list[Chunk]) -> None:
        self.chunks = list(chunks)

    def search_chunks(self, embedding: list[float], k: int = 4) -> list[tuple[str, float]]:
        scored = [(c.text, cosine(embedding, c.embedding)) for c in self.chunks]
        return sorted(scored, key=lambda x: x[1], reverse=True)[:k]

    def count_chunks(self) -> int:
        return len(self.chunks)


# ------------------------------------------------------------------ Postgres

LEAD_COLUMNS = [f.name for f in fields(Lead)]
JSON_COLUMNS = {"facts", "followups_sent", "checkins_sent"}


def _vec(embedding: list[float]) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in embedding) + "]"


class PgRepo:
    """Supabase Postgres + pgvector, using plain SQL (see sql/schema.sql)."""

    def __init__(self, database_url: str) -> None:
        import psycopg
        from psycopg.rows import dict_row

        self.conn = psycopg.connect(database_url, autocommit=True, row_factory=dict_row)

    def _q(self, sql: str, params: Any = None) -> list[dict[str, Any]]:
        with self.conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall() if cur.description else []

    @staticmethod
    def _lead_params(lead: Lead) -> dict[str, Any]:
        data = lead.to_dict()
        for col in JSON_COLUMNS:
            data[col] = json.dumps(data[col])
        return data

    @staticmethod
    def _lead(row: dict[str, Any] | None) -> Lead | None:
        if not row:
            return None
        data = {k: row[k] for k in LEAD_COLUMNS}
        data["id"] = str(data["id"])
        return Lead(**data)

    def create_lead(self, lead: Lead) -> Lead:
        cols = ", ".join(LEAD_COLUMNS)
        vals = ", ".join(f"%({c})s" for c in LEAD_COLUMNS)
        self._q(f"insert into leads ({cols}) values ({vals})", self._lead_params(lead))
        return lead

    def get_lead(self, lead_id: str) -> Lead | None:
        rows = self._q("select * from leads where id = %s", (lead_id,))
        return self._lead(rows[0] if rows else None)

    def find_lead(self, *, phone=None, email=None, session_id=None) -> Lead | None:
        for col, val in (("phone", phone), ("email", email), ("session_id", session_id)):
            if val:
                rows = self._q(f"select * from leads where {col} = %s limit 1", (val,))
                if rows:
                    return self._lead(rows[0])
        return None

    def update_lead(self, lead: Lead) -> Lead:
        sets = ", ".join(f"{c} = %({c})s" for c in LEAD_COLUMNS if c != "id")
        self._q(f"update leads set {sets} where id = %(id)s", self._lead_params(lead))
        return lead

    def delete_lead(self, lead_id: str) -> None:
        self._q("delete from leads where id = %s", (lead_id,))  # messages cascade

    def list_leads(self, demo: bool | None = None) -> list[Lead]:
        if demo is None:
            rows = self._q("select * from leads order by updated_at desc")
        else:
            rows = self._q("select * from leads where is_demo = %s order by updated_at desc", (demo,))
        return [self._lead(r) for r in rows]  # type: ignore[misc]

    def add_message(self, msg: Message) -> None:
        self._q(
            "insert into messages (id, lead_id, role, text, flags, created_at) values (%s,%s,%s,%s,%s,%s)",
            (msg.id, msg.lead_id, msg.role, msg.text, json.dumps(msg.flags), msg.created_at),
        )

    def get_messages(self, lead_id: str, limit: int | None = None) -> list[Message]:
        rows = self._q(
            "select * from (select * from messages where lead_id = %s order by created_at desc limit %s) m "
            "order by created_at",
            (lead_id, limit or 10_000),
        )
        return [Message(id=str(r["id"]), lead_id=str(r["lead_id"]), role=r["role"], text=r["text"],
                        flags=list(r["flags"] or []), created_at=r["created_at"]) for r in rows]

    def log_llm_call(self, call: LLMCall) -> None:
        self._q(
            "insert into llm_calls (id, lead_id, provider, model, tokens_in, tokens_out, cost_usd, ok, created_at) "
            "values (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (call.id, call.lead_id, call.provider, call.model, call.tokens_in, call.tokens_out,
             call.cost_usd, call.ok, call.created_at),
        )

    def list_llm_calls(self) -> list[LLMCall]:
        rows = self._q("select * from llm_calls")
        return [LLMCall(id=str(r["id"]), lead_id=str(r["lead_id"]) if r["lead_id"] else None,
                        provider=r["provider"], model=r["model"], tokens_in=r["tokens_in"],
                        tokens_out=r["tokens_out"], cost_usd=float(r["cost_usd"]), ok=r["ok"],
                        created_at=r["created_at"]) for r in rows]

    def add_order(self, order: Order) -> Order:
        self._q(
            "insert into orders (id, lead_id, kit, amount_inr, payment_id, paid_at) values (%s,%s,%s,%s,%s,%s)",
            (order.id, order.lead_id, order.kit, order.amount_inr, order.payment_id, order.paid_at),
        )
        return order

    def _order(self, r: dict[str, Any]) -> Order:
        return Order(id=str(r["id"]), lead_id=str(r["lead_id"]), kit=r["kit"], amount_inr=r["amount_inr"],
                     payment_id=r["payment_id"], paid_at=r["paid_at"])

    def find_order(self, payment_id: str) -> Order | None:
        rows = self._q("select * from orders where payment_id = %s", (payment_id,))
        return self._order(rows[0]) if rows else None

    def list_orders(self) -> list[Order]:
        return [self._order(r) for r in self._q("select * from orders")]

    def replace_chunks(self, chunks: list[Chunk]) -> None:
        self._q("delete from kb_chunks")
        for c in chunks:
            self._q("insert into kb_chunks (id, source, text, embedding) values (%s,%s,%s,%s::vector)",
                    (c.id, c.source, c.text, _vec(c.embedding)))

    def search_chunks(self, embedding: list[float], k: int = 4) -> list[tuple[str, float]]:
        rows = self._q(
            "select text, 1 - (embedding <=> %s::vector) as score from kb_chunks "
            "order by embedding <=> %s::vector limit %s",
            (_vec(embedding), _vec(embedding), k),
        )
        return [(r["text"], float(r["score"])) for r in rows]

    def count_chunks(self) -> int:
        return int(self._q("select count(*) as n from kb_chunks")[0]["n"])


def make_repo(storage: str, database_url: str) -> Repo:
    if storage == "postgres":
        if not database_url:
            raise RuntimeError("STORAGE=postgres needs DATABASE_URL")
        return PgRepo(database_url)
    return MemoryRepo()


def iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None
