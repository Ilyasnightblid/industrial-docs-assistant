"""Read-only queries. Counts and totals are computed by SQL, never by a model."""

from datetime import date

import psycopg
from psycopg.rows import dict_row


def _connect(database_url: str) -> psycopg.Connection:
    conn = psycopg.connect(database_url, row_factory=dict_row)
    conn.read_only = True
    return conn


def get_equipment(database_url: str, code: str) -> dict:
    code = code.strip().upper()
    with _connect(database_url) as conn:
        row = conn.execute(
            "SELECT code, name, site FROM maint.equipment WHERE code = %s", (code,)
        ).fetchone()
    return {"found": True, **row} if row else {"found": False, "code": code}


def get_equipment_history(
    database_url: str, code: str, date_from: date | None, date_to: date | None
) -> dict:
    equipment = get_equipment(database_url, code)
    if not equipment["found"]:
        return equipment
    params = {"code": equipment["code"], "from": date_from, "to": date_to}
    where = (
        "FROM maint.intervention WHERE equipment_code = %(code)s "
        "AND (%(from)s::date IS NULL OR date >= %(from)s::date) "
        "AND (%(to)s::date IS NULL OR date <= %(to)s::date)"
    )
    with _connect(database_url) as conn:
        totals = conn.execute(
            "SELECT count(*) AS intervention_count, "
            "count(*) FILTER (WHERE type = 'PANNE') AS breakdown_count, "
            f"coalesce(sum(duration_min), 0) AS total_duration_min {where}",
            params,
        ).fetchone()
        rows = conn.execute(
            f"SELECT date, type, description, duration_min {where} ORDER BY date DESC LIMIT 50",
            params,
        ).fetchall()
    return {
        "found": True,
        "code": equipment["code"],
        "name": equipment["name"],
        "date_from": date_from.isoformat() if date_from else None,
        "date_to": date_to.isoformat() if date_to else None,
        **totals,
        "interventions": [{**r, "date": r["date"].isoformat()} for r in rows],
    }
