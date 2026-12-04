"""Present the completed 20-CF104 CFD comparison as a fixed, auditable archive."""

from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "assets" / "cfd_supplier20"
ORIGINAL_SHA = "4d3a426ae2fb0acffd4b4d0a6d10cc936e94ba83d04fef7a21bfe5e4082bb5f0"
WIDE_SHA = "47154b381560b10b58d2729f9e2ae79dc90ff1f24af8a7640d36a41b15f68060"
WIDE_LF_SHA = "f1995775dbf951697d994d89fd42f0576e0f2ce719ad45adc018f63bc6e369f0"


def _canonical_wide_dxf(source: bytes) -> bytes:
    """Restore the archived CRLF bytes if Git normalized the DXF on checkout."""
    source_sha = hashlib.sha256(source).hexdigest()
    if source_sha == WIDE_SHA:
        return source
    if source_sha == WIDE_LF_SHA:
        restored = source.replace(b"\n", b"\r\n")
        if hashlib.sha256(restored).hexdigest() == WIDE_SHA:
            return restored
    raise ValueError("El DXF ampliado no coincide con el ensayo CFD archivado.")


def wide_dxf_bytes() -> bytes:
    """Return the exact widened DXF used by the archived CFD case."""
    return _canonical_wide_dxf((ARCHIVE / "wide_source.dxf").read_bytes())


def archived_wide_layout() -> tuple[tuple[float, ...], tuple[str, ...]]:
    """Return positions and banks in route order, keeping the paired station."""
    with (ARCHIVE / "locations.csv").open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    if len(rows) != 20:
        raise ValueError("El ensayo archivado requiere exactamente 20 estaciones.")
    positions = tuple(float(row["progresiva_m_aproximada"]) for row in rows)
    banks = tuple(row["margen_hipotesis"] for row in rows)
    if any(bank not in ("Exterior", "Interior") for bank in banks):
        raise ValueError("El archivo de posiciones contiene una margen desconocida.")
    return positions, banks


def render_archived_flow(*, key: str) -> None:
    """Show the saved CFD fields without implying a live OpenFOAM rerun."""
    view = st.radio("Campo OpenFOAM guardado", ["2D animado", "3D interactivo"],
                    horizontal=True, key=key)
    html_name = "flow_2d.html.gz" if view == "2D animado" else "flow_3d.html.gz"
    with gzip.open(ARCHIVE / html_name, "rt", encoding="utf-8") as file:
        components.html(file.read(), height=800, scrolling=True)
    st.caption("Campo CFD archivado del DXF ampliado, 20 CF104 al 70 % hipotético. "
               "Las orillas y bombas permanecen fijas; los puntos blancos son trazadores "
               "visuales, no partículas resueltas ni trayectorias de visitantes. "
               "El 3D requiere WebGL.")


def load_archive() -> dict:
    data = json.loads((ARCHIVE / "summary.json").read_text(encoding="utf-8"))
    if data.get("schema") != 1 or data.get("original_sha") != ORIGINAL_SHA or data.get("wide_sha") != WIDE_SHA:
        raise ValueError("El archivo CFD de 20 bombas no coincide con su geometría.")
    return data


def _case_row(label: str, case: dict) -> dict:
    lap = case["lap_min"]
    return {
        "Escenario guardado": label,
        "Vuelta hidráulica": f"{lap:.2f} min" if lap is not None else "Sin avance continuo",
        "Retorno local": f"{100 * case['reverse_fraction']:.1f} %",
        "Zona ancha lenta": f"{100 * case['wide_slow_fraction']:.1f} %",
        "P95 angostos": f"{case['narrow_p95_m_s']:.3f} m/s",
        "Playa mediana": f"{case['beach_median_m_s']:.3f} m/s",
    }


def render_supplier20_decision(*, source_bytes: bytes, depth_m: float,
                               floor_n: float, wall_n: float,
                               active_modules: int, speed_pct: float,
                               unit_flow_m3_h: float, turnover_h: float,
                               positions_m: tuple[float, ...] = (),
                               banks: tuple[str, ...] = ()) -> bool:
    """Return whether the active DXF belongs to either completed comparison."""
    raw_sha = hashlib.sha256(source_bytes).hexdigest()
    normalized_sha = hashlib.sha256(source_bytes.replace(b"\r\n", b"\n")).hexdigest()
    sha = (WIDE_SHA if raw_sha == WIDE_LF_SHA else
           raw_sha if raw_sha in (ORIGINAL_SHA, WIDE_SHA) else normalized_sha)
    if sha not in (ORIGINAL_SHA, WIDE_SHA):
        return False
    data = load_archive()
    cases = data["cases"]
    best = cases["wide_relocated_70"]
    from core.riverflow_supplier_photo import load_supplier_photo
    from core.riverflow_supplier_photo_cfd import (
        ANGLE20, CURRENT, TANGENT, _row, load_pdf_bank_cfd,
        section_velocity_figure,
    )

    photo_cases = load_pdf_bank_cfd()["result"]["cases"]
    st.subheader("Decisión de trabajo · 20 CF104")
    st.success("Usar el DXF ampliado y 20 CF104 ajustables como base de anteproyecto "
               "y presupuesto. La posición y el VFD de obra siguen pendientes de "
               "validación hidráulica; el estudio local no exige contratar otra corrida.")
    if sha == ORIGINAL_SHA:
        st.info("Está viendo el DXF original. La opción recomendada procede del DXF "
                "ampliado; cárguelo para comparar sus dimensiones con el menú activo.")

    st.markdown("**Comparación más reciente · mismo DXF ampliado y 20 bombas**")
    scenario_labels = {
        "Referencia local": CURRENT,
        "Plano Riverflow · tangencial": TANGENT,
        "Plano Riverflow · 20° al centro": ANGLE20,
    }
    selected = st.radio("Escenario para leer", list(scenario_labels), index=1,
                        horizontal=True, key="rf_decision_read_case")
    selected_case = photo_cases[scenario_labels[selected]]
    cards = st.columns(4)
    cards[0].metric("Vuelta hidráulica",
                    f"{selected_case['projected_stationary_hydraulic_lap_min']:.2f} min")
    cards[1].metric("Retorno local",
                    f"{100*selected_case['reverse_volume_fraction']:.2f} %")
    cards[2].metric("Paso ancho lento",
                    f"{100*selected_case['regions']['wide_passage']['volume_fraction_below_0_15']:.1f} %")
    cards[3].metric("P95 en estrechos",
                    f"{selected_case['regions']['narrow_passage']['p95_m_s']:.3f} m/s")
    st.caption(f"Playa principal: mediana {selected_case['regions']['main_beach']['median_m_s']:.3f} m/s. "
               "Los porcentajes corresponden al volumen de la malla en cada zona.")
    with st.expander("Ver tabla de los tres escenarios"):
        st.dataframe([
            _row("Referencia local · 16 exterior / 4 interior", photo_cases[CURRENT]),
            _row("Plano Riverflow · descarga tangencial supuesta", photo_cases[TANGENT]),
            _row("Plano Riverflow · 20° al centro supuestos", photo_cases[ANGLE20]),
        ], hide_index=True, width="stretch")
    st.plotly_chart(section_velocity_figure(photo_cases), width="stretch")
    st.caption("La línea muestra el avance medio por sección de 8 m, no la velocidad "
               "de cada visitante. La franja <0,15 m/s es un indicador de diagnóstico, "
               "no un límite de seguridad. Las zonas anchas y la playa se evalúan "
               "por separado en la tabla.")
    st.caption("Los tres casos usan 5.352 celdas, profundidad nominal 1,20 m, "
               "Manning 0,013/0,025 y 319,9 m³/h por bomba a un VFD 70 % hipotético. "
               "El plano se trasladó al DXF aproximadamente (±20 m); la orientación "
               "de los puertos no fue confirmada. La referencia termina a 1.200 s y "
               "los casos del plano continúan desde ese campo hasta 1.800 s. "
               "La vuelta es una proyección hidráulica por secciones, no el tiempo "
               "de una persona. La comparación todavía no valida compra ni seguridad.")

    st.markdown("**Datos pendientes y cómo tratarlos sin otra simulación pagada**")
    st.dataframe([
        {"Dato": "Posición y orientación exactas", "Tratamiento actual":
         "Mantener ±20 m y comparar las dos orientaciones ensayadas"},
        {"Dato": "Caudal–altura y VFD instalado", "Tratamiento actual":
         "Mostrar 70 % y 319,9 m³/h como hipótesis, no como consigna"},
        {"Dato": "Alcance y cobertura de los chorros", "Tratamiento actual":
         "Comparar retornos y zonas lentas; no asignar distancia fija al chorro"},
        {"Dato": "Tiempo real de flotadores", "Tratamiento actual":
         "Presentar la vuelta hidráulica por secciones como proyección"},
    ], hide_index=True, width="stretch")
    st.caption("La filtración requiere por separado cotas y volumen definitivos, "
               "tiempo de recambio elegido, curva del circuito y selección de filtros.")
    with st.expander("Descargar ficha de 20 estaciones · completar cuando haya datos"):
        columns = ("numero_riverflow", "progresiva_aproximada_m", "margen_leida_del_plano",
                   "x_descarga_m", "y_descarga_m", "cota_descarga_m",
                   "x_toma_m", "y_toma_m", "angulo_horizontal_deg",
                   "angulo_vertical_deg", "vfd_pct", "caudal_m3_h", "tdh_m",
                   "velocidad_puertos_m_s", "ancho_cubierto_m",
                   "alcance_validado_m")
        stream = io.StringIO()
        writer = csv.writer(stream)
        writer.writerow(columns)
        for station in load_supplier_photo()["positions"]:
            writer.writerow((station["supplier_number"], station["chainage_m_approx"],
                             station["bank"], *("" for _ in range(len(columns) - 3))))
        st.download_button("Descargar CSV · 20 estaciones", stream.getvalue(),
                           file_name="nya_riverflow_20_estaciones_datos_pendientes.csv",
                           mime="text/csv", key="rf_supplier_20_data_request")
        st.caption("Las progresivas y márgenes precargadas son lecturas aproximadas "
                   "del plano. Los campos vacíos pueden completarse con diseño local "
                   "o mediciones de puesta en marcha; la app no los presupone.")

    with st.expander("Archivo anterior · distribución local de 20 bombas"):
        a, b, c, d = st.columns(4)
        a.metric("Vuelta hidráulica proyectada", f"{best['lap_min']:.2f} min")
        b.metric("Retorno local", f"{100 * best['reverse_fraction']:.1f} %")
        c.metric("Zona ancha lenta", f"{100 * best['wide_slow_fraction']:.1f} %")
        d.metric("Filtración teórica · 4 h", f"{data['wide_volume_m3'] / 4:,.0f} m³/h")
        st.caption("Vuelta = suma de 67 secciones del campo CFD final, no recorrido "
                   "de personas. Retorno = volumen con velocidad longitudinal "
                   "< −0,02 m/s. Zona ancha lenta = volumen de paso < 0,15 m/s "
                   "fuera de las descargas; indicador comparativo. Filtración y "
                   "propulsión son circuitos separados.")
        st.dataframe([
            _case_row("Original · 20 al 100 %", cases["original_reference_100"]),
            _case_row("Original · VFD por zonas", cases["original_zonal"]),
            _case_row("Ampliado · base 100 %", cases["wide_reference_100"]),
            _case_row("Ampliado · reubicadas 100 %", cases["wide_relocated_100"]),
            _case_row("Ampliado · reubicadas 70 %", best),
        ], hide_index=True, width="stretch")
        st.caption("Estas cinco filas pertenecen al archivo anterior. La máscara de "
                   "6 m y el método son iguales dentro de cada DXF; ambos DXF tienen "
                   "geometrías y volúmenes distintos.")

    mismatches = []
    if sha != WIDE_SHA:
        mismatches.append("DXF")
    if abs(depth_m - 1.2) > .01:
        mismatches.append("profundidad")
    if abs(floor_n - .013) > .0001 or abs(wall_n - .025) > .0001:
        mismatches.append("Manning")
    if active_modules != 20:
        mismatches.append("cantidad de bombas")
    if abs(speed_pct - 70) > .5:
        mismatches.append("VFD")
    if abs(unit_flow_m3_h - best["unit_flow_m3_h"]) > .05 * best["unit_flow_m3_h"]:
        mismatches.append("caudal por bomba")
    archive_positions, archive_banks = archived_wide_layout()
    layout_matches = (len(positions_m) == 20 and len(banks) == 20 and
                      all(abs(a - b) < .1 for a, b in zip(positions_m, archive_positions))
                      and banks == archive_banks)
    if not layout_matches:
        mismatches.append("posiciones/orillas")
    if mismatches:
        st.warning("El menú activo difiere del archivo local anterior en: " +
                   ", ".join(mismatches) + ". Cambiar controles no vuelve a "
                   "ejecutar OpenFOAM; las comparaciones conservan sus entradas archivadas.")
    else:
        st.info("DXF, profundidad, Manning, cantidad, VFD, caudal unitario y "
                "posiciones/orillas coinciden con el archivo local anterior. "
                "El perfil de playa del modelo rápido y la malla CFD usan "
                "discretizaciones distintas.")
    if abs(turnover_h - 4) > .01:
        st.caption(f"El menú calcula filtración a {turnover_h:g} h; la cifra de la tarjeta "
                   "corresponde exclusivamente al ensayo de 4 h.")

    st.caption("Para ver el campo animado de los tres casos, abra «Mapa y flujo» "
               "→ «Plano y recorrido 2D/3D». Las comparaciones anteriores siguen "
               "disponibles en los archivos desplegables de esta hoja.")
    with st.expander("Ver las 20 posiciones provisionales", expanded=False):
        with (ARCHIVE / "locations.csv").open(encoding="utf-8-sig", newline="") as file:
            st.dataframe(list(csv.DictReader(file)), hide_index=True, width="stretch")
        st.caption("La estación 2 se trasladó por criterio del ensayo a una zona ancha "
                   "cerca del metro 155. Riverflow no indicó ese cambio ni confirmó "
                   "márgenes, ángulos o cotas de estas posiciones.")
    st.caption("Modelo 3D de tapa rígida, cuatro capas; Manning como arrastre equivalente; "
               "dos tomas y siete puertos agregados, sin chorros individuales. El caudal "
               "al 70 % depende de curva digitalizada y pérdidas locales supuestas. "
               "Hay 1,3 % de retorno local y falta comprobar sensibilidad temporal del "
               "caso recomendado; no certifica comodidad ni seguridad.")
    return True
