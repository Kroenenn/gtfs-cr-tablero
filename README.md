# Los buses de Costa Rica en datos

[English below](#english)

Tablero web con los datos de **GTFS Cero**, un feed de los buses de Costa Rica.
Es un proyecto personal de portafolio. No es un sitio oficial.

**Datos abiertos de SIMOVI, Universidad de Costa Rica; se usan con crédito al laboratorio.**
[Comunicado de GTFS Cero](https://infotp.simovi.org/comunicados/gtfs-cero).

![Captura del tablero](docs/captura-escritorio.png)

## Quién hizo qué

- **Equipo de SIMOVI (Universidad de Costa Rica):** el feed GTFS Cero, elaborado en el marco del
  proyecto InfoTP para el MOPT y el CTP.
  [Comunicado](https://infotp.simovi.org/comunicados/gtfs-cero) ·
  [descarga](https://feeds.simovi.org/tpcr/cero.zip)
- **Oscar:** es parte del equipo de SIMOVI (ingresó oficialmente en mayo de 2026). Con el equipo,
  documentó de dónde sale cada campo de GTFS Cero y escribió la primera versión de los scripts.
  El feed es un trabajo colectivo. Este tablero (proceso de datos, validaciones, sitio y
  automatización) es su proyecto personal.

## Cómo correrlo

Requiere [uv](https://docs.astral.sh/uv/).

```sh
uv run pytest
uv run python -m pipeline.build   # baja ~96 MB a ~/.cache/gtfs-cr-tablero
uv run python -m http.server -d site 8000
```

El feed y los resúmenes generados no se guardan en el repositorio.

## Cómo se cuenta

- **Día laborable:** un martes según `calendar.txt`, sin feriados.
- **Salidas por hora:** hora de la primera parada de cada viaje. 25:10 cuenta como 1 a. m.
- **Salidas por parada:** pasos por la parada, sin contar la última de cada viaje.
- **Provincia:** primer dígito del código en `stop_id` (`PBA-1....` es San José). Es una
  convención observada en este feed, no parte del estándar; el proceso falla si deja de cumplirse.
- No se publican nombres ni contactos de operadores.

## Licencia

- **Código:** [MIT](LICENSE).
- **Datos:** la licencia MIT no los cubre. Datos abiertos de SIMOVI, Universidad de Costa Rica; se
  usan con crédito al laboratorio. Esto vale también para las capturas y los resúmenes.

---

## English

A web dashboard built on **GTFS Cero**, a feed of Costa Rica's buses. Personal portfolio
project, not an official site. The site text is in Spanish.

**Open data from SIMOVI, University of Costa Rica; used with credit to the lab.**
[GTFS Cero announcement](https://infotp.simovi.org/comunicados/gtfs-cero) (Spanish).

**Who did what**

- **SIMOVI team (University of Costa Rica):** the GTFS Cero feed, produced within the InfoTP
  project for the Ministry of Public Works and Transport (MOPT) and the Public Transport Council (CTP).
- **Oscar:** is part of the SIMOVI team (officially joined in May 2026). With the team, he
  documented where each GTFS Cero field comes from and wrote the first version of the scripts.
  The feed is a collective effort. This dashboard (data pipeline, checks, website and automation)
  is his personal project.

**How it works:** a Python + DuckDB script downloads the feed, validates it and writes small JSON
and CSV summaries; a static page with no libraries draws them.

**Run it:** `uv run pytest`, then `uv run python -m pipeline.build`, then
`uv run python -m http.server -d site 8000`.

**License:** the code is [MIT](LICENSE). The license does not cover the data: open data from SIMOVI,
University of Costa Rica, used with credit to the lab. That includes screenshots and summaries.
