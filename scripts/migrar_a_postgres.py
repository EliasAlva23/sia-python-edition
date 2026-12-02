"""Copia los datos de una base SQLite del SIA a PostgreSQL (por ejemplo, Supabase).

Uso (desde la raíz del proyecto):
    $env:SIA_DATABASE_URL = "postgresql://usuario:clave@host:5432/postgres"
    python scripts/migrar_a_postgres.py database.db            # base destino vacía
    python scripts/migrar_a_postgres.py database.db --forzar   # reemplaza lo que haya en el destino

Qué hace:
  1. crea el esquema en PostgreSQL (lo mismo que hace la app al arrancar);
  2. si el destino ya tiene usuarios, se detiene (salvo con --forzar);
  3. vacía las tablas del destino y copia todas las filas, conservando los id, en orden de claves foráneas;
  4. ajusta los contadores autonuméricos para que los próximos id sigan después del último copiado.
Todo ocurre en una sola transacción: si algo falla, el destino queda como estaba.
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

LOTE = 500


def migrar(origen: Path, url: str, forzar: bool = False) -> dict[str, int]:
    import psycopg

    from core import database
    from core.postgres import TABLAS_CON_ID

    os.environ["SIA_DATABASE_URL"] = url
    database.init_db()  # esquema al día en el destino

    fuente = sqlite3.connect(origen)
    fuente.row_factory = sqlite3.Row
    copiadas: dict[str, int] = {}
    with psycopg.connect(url, prepare_threshold=None) as destino:
        usuarios = destino.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]
        if usuarios and not forzar:
            raise SystemExit(f"El destino ya tiene {usuarios} usuarios. Usá --forzar para reemplazar sus datos.")
        destino.execute("TRUNCATE " + ", ".join(database.TABLAS) + " RESTART IDENTITY CASCADE")
        tablas_origen = {f[0] for f in fuente.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        for tabla in database.TABLAS:
            if tabla not in tablas_origen:
                continue
            en_destino = {f[0] for f in destino.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = current_schema() AND table_name = %s", (tabla,))}
            columnas = [c[1] for c in fuente.execute(f"PRAGMA table_info({tabla})") if c[1] in en_destino]
            lista = ", ".join(columnas)
            marcas = ", ".join(["%s"] * len(columnas))
            cursor = fuente.execute(f"SELECT {lista} FROM {tabla}")
            total = 0
            with destino.cursor() as cur:
                while filas := cursor.fetchmany(LOTE):
                    cur.executemany(f"INSERT INTO {tabla} ({lista}) VALUES ({marcas})", [tuple(f) for f in filas])
                    total += len(filas)
            copiadas[tabla] = total
            if tabla in TABLAS_CON_ID:
                destino.execute(
                    f"SELECT setval(pg_get_serial_sequence('{tabla}', 'id'), "
                    f"GREATEST(COALESCE(MAX(id), 0), 1), MAX(id) IS NOT NULL) FROM {tabla}")
        destino.execute(
            "INSERT INTO config (clave, valor) VALUES ('schema_version', %s) "
            "ON CONFLICT (clave) DO UPDATE SET valor = excluded.valor", (database.SCHEMA_VERSION,))
    fuente.close()
    return copiadas


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("origen", nargs="?", default=str(RAIZ / "database.db"), help="archivo SQLite de origen")
    parser.add_argument("--url", default=os.environ.get("SIA_DATABASE_URL"), help="cadena de conexión de destino")
    parser.add_argument("--forzar", action="store_true", help="reemplazar los datos que ya tenga el destino")
    args = parser.parse_args()
    origen = Path(args.origen)
    if not origen.exists():
        raise SystemExit(f"No existe {origen}.")
    if not args.url:
        raise SystemExit("Falta la cadena de conexión: definí SIA_DATABASE_URL o pasá --url.")
    for tabla, total in migrar(origen, args.url, args.forzar).items():
        print(f"  ✔ {tabla:<20} {total:>7} filas")
    print("Migración completa.")


if __name__ == "__main__":
    main()
