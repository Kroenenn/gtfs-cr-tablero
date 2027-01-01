"""Baja el feed GTFS, lo valida y escribe resúmenes livianos para el sitio y para Power BI."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path

import duckdb

URL = "https://feeds.simovi.org/tpcr/cero.zip"
CACHE = Path(os.environ.get("GTFS_CACHE", Path.home() / ".cache" / "gtfs-cr-tablero"))
REQUIRED = ["agency", "routes", "trips", "stops", "stop_times", "calendar", "feed_info"]
PROVINCES = ["San José", "Alajuela", "Cartago", "Heredia", "Guanacaste", "Puntarenas", "Limón"]


class FeedError(Exception):
    pass


def download(url: str = URL) -> Path:
    CACHE.mkdir(parents=True, exist_ok=True)
    target = CACHE / "cero.zip"
    partial = target.with_suffix(".part")
    with urllib.request.urlopen(url, timeout=120) as response, partial.open("wb") as out:
        shutil.copyfileobj(response, out)
    partial.replace(target)
    return target


def load(con: duckdb.DuckDBPyConnection, zip_path: Path, workdir: Path) -> None:
    with zipfile.ZipFile(zip_path) as archive:
        names = set(archive.namelist())
        missing = [f"{t}.txt" for t in REQUIRED if f"{t}.txt" not in names]
        if missing:
            raise FeedError(f"Faltan archivos en el feed: {', '.join(missing)}")
        for table in REQUIRED:
            # Solo se extraen nombres conocidos: nada de rutas que vengan del zip.
            path = workdir / f"{table}.txt"
            with archive.open(f"{table}.txt") as source, path.open("wb") as out:
                shutil.copyfileobj(source, out)
            con.read_csv(str(path), header=True, all_varchar=True).create(table)


def one(con: duckdb.DuckDBPyConnection, sql: str):
    return con.execute(sql).fetchone()[0]


def rows(con: duckdb.DuckDBPyConnection, sql: str) -> list[dict]:
    cursor = con.execute(sql)
    names = [c[0] for c in cursor.description]
    return [dict(zip(names, r)) for r in cursor.fetchall()]


# Cada consulta cuenta filas que rompen una regla.
CHECKS = {
    "rutas con route_id repetido": "SELECT count(*) - count(DISTINCT route_id) FROM routes",
    "paradas con stop_id repetido": "SELECT count(*) - count(DISTINCT stop_id) FROM stops",
    "viajes con trip_id repetido": "SELECT count(*) - count(DISTINCT trip_id) FROM trips",
    "viajes sin ruta": "SELECT count(*) FROM trips ANTI JOIN routes USING (route_id)",
    "viajes sin calendario": "SELECT count(*) FROM trips ANTI JOIN calendar USING (service_id)",
    "pasos sin viaje": "SELECT count(*) FROM stop_times ANTI JOIN trips USING (trip_id)",
    "pasos sin parada": "SELECT count(*) FROM stop_times ANTI JOIN stops USING (stop_id)",
    "horas mal formadas": "SELECT count(*) FROM stop_times "
    "WHERE departure_time IS NULL OR NOT regexp_full_match(departure_time, '\\d{1,2}:\\d\\d:\\d\\d')",
    "paradas fuera de Costa Rica": "SELECT count(*) FROM stops WHERE stop_lat IS NULL "
    "OR stop_lon IS NULL OR stop_lat::DOUBLE NOT BETWEEN 5 AND 11.3 "
    "OR stop_lon::DOUBLE NOT BETWEEN -87.2 AND -82.4",
    "paradas sin código de provincia": "SELECT count(*) FROM stops "
    "WHERE NOT regexp_matches(stop_id, '^[A-Z]+-[1-7]\\d{4}-')",
    "viajes con menos de dos paradas": "SELECT count(*) FROM (SELECT trip_id FROM trips "
    "LEFT JOIN stop_times USING (trip_id) GROUP BY trip_id HAVING count(stop_id) < 2)",
}


def validate(con: duckdb.DuckDBPyConnection) -> list[dict]:
    results = [{"regla": name, "fallas": one(con, sql)} for name, sql in CHECKS.items()]
    broken = [f"{r['regla']}: {r['fallas']}" for r in results if r["fallas"]]
    if broken:
        raise FeedError("El feed no pasa la validación:\n  " + "\n  ".join(broken))
    return results


def summarize(con: duckdb.DuckDBPyConnection) -> dict:
    con.execute("""
        CREATE TABLE service AS SELECT service_id,
            monday::INT + tuesday::INT + wednesday::INT + thursday::INT + friday::INT
              + saturday::INT + sunday::INT AS week,
            tuesday::INT AS laborable, saturday::INT AS sabado, sunday::INT AS domingo
        FROM calendar;
        CREATE TABLE trip AS SELECT trip_id, route_id, week, laborable, sabado, domingo
        FROM trips JOIN service USING (service_id);
        CREATE TABLE pass AS SELECT trip_id, stop_id,
            stop_sequence::INT AS seq, split_part(departure_time, ':', 1)::INT % 24 AS hour
        FROM stop_times;
        CREATE TABLE ends AS SELECT trip_id, min(seq) AS first_seq, max(seq) AS last_seq
        FROM pass GROUP BY trip_id;
        CREATE TABLE stop AS SELECT stop_id, stop_name, stop_lat::DOUBLE AS lat,
            stop_lon::DOUBLE AS lon, regexp_extract(stop_id, '^[A-Z]+-([1-7])', 1)::INT AS province
        FROM stops;
        -- Salidas por parada: la última parada de un viaje es llegada, no salida.
        CREATE TABLE stop_service AS SELECT p.stop_id,
            sum(t.laborable) AS laborable, sum(t.week) AS week,
            count(DISTINCT t.route_id) AS routes
        FROM pass p JOIN trip t USING (trip_id) JOIN ends e USING (trip_id)
        WHERE p.seq < e.last_seq GROUP BY p.stop_id;
        CREATE TABLE route_province AS SELECT DISTINCT t.route_id, s.province
        FROM pass p JOIN trip t USING (trip_id) JOIN stop s USING (stop_id);
    """)
    hours = rows(con, """
        SELECT h.hour::INT AS hora, coalesce(sum(t.laborable), 0)::INT AS laborable,
            coalesce(sum(t.sabado), 0)::INT AS sabado, coalesce(sum(t.domingo), 0)::INT AS domingo
        FROM range(24) AS h(hour)
        LEFT JOIN (pass p JOIN ends e ON p.trip_id = e.trip_id AND p.seq = e.first_seq
                   JOIN trip t ON t.trip_id = p.trip_id) ON p.hour = h.hour
        GROUP BY h.hour ORDER BY h.hour
    """)
    provinces = rows(con, """
        SELECT s.province AS codigo, count(*)::INT AS paradas,
            (SELECT count(*) FROM route_province r WHERE r.province = s.province)::INT AS rutas
        FROM stop s GROUP BY s.province ORDER BY rutas DESC
    """)
    for p in provinces:
        p["provincia"] = PROVINCES[p["codigo"] - 1]
    top = rows(con, """
        SELECT s.stop_name AS parada, s.province AS codigo, v.laborable::INT AS salidas,
            v.routes::INT AS rutas
        FROM stop_service v JOIN stop s USING (stop_id)
        ORDER BY salidas DESC, parada, s.stop_id LIMIT 10
    """)
    for t in top:
        t["provincia"] = PROVINCES[t.pop("codigo") - 1]
    info = rows(con, "SELECT * FROM feed_info")[0]
    totals = rows(con, """
        SELECT (SELECT count(*) FROM routes)::INT AS rutas,
            (SELECT count(*) FROM stops)::INT AS paradas,
            (SELECT count(DISTINCT agency_id) FROM routes)::INT AS operadores,
            (SELECT sum(week) FROM trip)::INT AS viajes_semana,
            (SELECT sum(laborable) FROM trip)::INT AS viajes_laborable,
            (SELECT sum(domingo) FROM trip)::INT AS viajes_domingo,
            (SELECT count(*) FROM (SELECT route_id FROM route_province GROUP BY route_id
                                   HAVING count(*) > 1))::INT AS rutas_entre_provincias,
            (SELECT count(*) FROM stop s LEFT JOIN stop_service v USING (stop_id)
             WHERE coalesce(v.laborable, 0) < 16)::INT AS paradas_poco_servicio
    """)[0]
    return {
        "feed": {
            "version": info.get("feed_version"),
            "desde": info.get("feed_start_date"),
            "hasta": info.get("feed_end_date"),
            "publica": info.get("feed_publisher_name"),
        },
        "totales": totals,
        "horas": hours,
        "provincias": provinces,
        "paradas_top": top,
    }


def stop_points(con: duckdb.DuckDBPyConnection) -> list[list[int]]:
    """[longitud, latitud, salidas en día laborable] con 4 decimales (unos 11 m)."""
    return [
        list(r)
        for r in con.execute("""
            SELECT round(lon * 10000)::INT, round(lat * 10000)::INT,
                coalesce(v.laborable, 0)::INT
            FROM stop LEFT JOIN stop_service v USING (stop_id) ORDER BY 3, 1, 2
        """).fetchall()
    ]


def write_csv(path: Path, data: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)


def build(zip_path: Path, out: Path) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        con = duckdb.connect()
        try:
            load(con, zip_path, Path(tmp))
            checks = validate(con)
            summary = summarize(con)
            points = stop_points(con)
        finally:
            con.close()
    with zip_path.open("rb") as handle:
        summary["feed"]["sha256"] = hashlib.file_digest(handle, "sha256").hexdigest()
    summary["validacion"] = checks
    (out / "powerbi").mkdir(parents=True, exist_ok=True)
    compact = {"ensure_ascii": False, "separators": (",", ":")}
    (out / "resumen.json").write_text(json.dumps(summary, **compact), encoding="utf-8")
    (out / "paradas.json").write_text(json.dumps(points, **compact), encoding="utf-8")
    for name in ("horas", "provincias", "paradas_top"):
        write_csv(out / "powerbi" / f"{name}.csv", summary[name])
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, help="usar un zip ya descargado")
    parser.add_argument("--out", type=Path, default=Path("site/data"))
    args = parser.parse_args()
    try:
        summary = build(args.zip or download(), args.out)
    except FeedError as error:
        raise SystemExit(str(error)) from error
    print(f"Listo en {args.out}: {summary['totales']}")


if __name__ == "__main__":
    main()
