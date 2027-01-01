import json
import zipfile

import pytest

from pipeline.build import FeedError, build

FEED = {
    "agency": "agency_id,agency_name\n1,Operador\n",
    "routes": "route_id,agency_id,route_long_name\nR1,1,Uno\n",
    "trips": "route_id,service_id,trip_id\nR1,S,T1\nR1,S,T2\n",
    "stops": "stop_id,stop_name,stop_lat,stop_lon\n"
    "PBA-10101-001,A,9.93,-84.08\nPBA-20101-001,B,10.01,-84.21\n",
    "stop_times": "trip_id,departure_time,stop_id,stop_sequence\n"
    "T1,05:00:00,PBA-10101-001,1\nT1,05:30:00,PBA-20101-001,2\n"
    "T2,25:10:00,PBA-10101-001,1\nT2,25:40:00,PBA-20101-001,2\n",
    "calendar": "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday\n"
    "S,1,1,1,1,1,0,0\n",
    "feed_info": "feed_publisher_name,feed_version,feed_start_date,feed_end_date\n"
    "Prueba,1,20260101,20261231\n",
}


def make_zip(path, **changes):
    with zipfile.ZipFile(path, "w") as archive:
        for name, text in {**FEED, **changes}.items():
            if text is not None:
                archive.writestr(f"{name}.txt", text)
    return path


def test_resume_viajes_horas_y_provincias(tmp_path):
    summary = build(make_zip(tmp_path / "f.zip"), tmp_path / "out")
    assert summary["totales"]["viajes_semana"] == 10
    assert summary["totales"]["rutas_entre_provincias"] == 1
    hours = {h["hora"]: h["laborable"] for h in summary["horas"]}
    assert hours[5] == 1 and hours[1] == 1  # 25:10 es la 1 a. m.
    assert {p["provincia"] for p in summary["provincias"]} == {"San José", "Alajuela"}
    # La última parada de cada viaje no cuenta como salida.
    assert [t["salidas"] for t in summary["paradas_top"]] == [2]
    assert json.loads((tmp_path / "out" / "paradas.json").read_text())[-1] == [-840800, 99300, 2]
    assert (tmp_path / "out" / "powerbi" / "horas.csv").exists()


def test_rechaza_un_paso_sin_parada(tmp_path):
    bad = FEED["stop_times"] + "T1,06:00:00,PBA-10101-999,3\n"
    with pytest.raises(FeedError, match="pasos sin parada"):
        build(make_zip(tmp_path / "f.zip", stop_times=bad), tmp_path / "out")


def test_rechaza_un_feed_incompleto(tmp_path):
    with pytest.raises(FeedError, match="stops.txt"):
        build(make_zip(tmp_path / "f.zip", stops=None), tmp_path / "out")
