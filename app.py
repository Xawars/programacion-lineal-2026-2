"""Pantalla. El número lo calcula codigo/gran_m.py. El simplex revisado compara."""

import hashlib
import html

import streamlit as st

from codigo.archivo_problema import a_csv, a_json, desde_texto
from codigo.grafico import figura
from codigo.gran_m import PRESETS, Problema, fraccion, resolver, texto_valor
from codigo.pdf_paso import generar_pdf
from codigo.simplex_revisado import resolver_revisado

st.set_page_config(page_title="Gran M", layout="wide")


def inyectar_estilo(px):
    st.markdown(
        f"""
        <style>
        html {{ font-size: {px}px; }}
        .block-container {{ padding-top: 1.1rem; max-width: 1200px; }}
        div[data-testid="stWidgetLabel"] p,
        div[data-testid="stMarkdownContainer"] p,
        .stTextInput input,
        .stNumberInput input,
        .stSelectbox div[data-baseweb="select"] {{
            font-size: {px}px !important;
        }}
        .stButton button {{ font-size: {max(px - 1, 16)}px !important; }}
        .tabla-scroll {{ overflow-x: auto; margin: 0.4em 0 0.8em; }}
        .tabla-gm {{
            border-collapse: collapse;
            width: max-content;
            min-width: 100%;
            font-size: {px}px;
        }}
        .tabla-gm th, .tabla-gm td {{
            border: 1px solid color-mix(in srgb, currentColor 22%, transparent);
            padding: 0.55em 0.75em;
            text-align: center;
            white-space: nowrap;
            color: inherit;
            background: transparent;
        }}
        .tabla-gm th {{ font-weight: 700; }}
        .tabla-gm th.col-entra,
        .tabla-gm td.col-entra,
        .leyenda .col-entra {{
            background: #ffe8a3 !important;
            color: #1c1915 !important;
        }}
        .tabla-gm td.fila-sale,
        .leyenda .fila-sale {{
            background: #b7e4c7 !important;
            color: #1c1915 !important;
        }}
        .tabla-gm td.celda-pivote,
        .leyenda .celda-pivote {{
            background: #ef9a4a !important;
            color: #1c1915 !important;
            font-weight: 700;
        }}
        .marca {{
            display: flex;
            align-items: center;
            min-height: 2.5em;
            font-weight: 700;
        }}
        .tarjeta {{
            border: 1px solid color-mix(in srgb, currentColor 22%, transparent);
            border-radius: 12px;
            padding: 0.75em 0.9em;
            background: transparent;
            color: inherit;
            margin-bottom: 0.4em;
        }}
        .tarjeta .nombre {{ color: inherit; font-size: {px}px; }}
        .tarjeta .valor {{ color: inherit; font-weight: 700; font-size: {int(px * 1.7)}px; line-height: 1.15; }}
        .leyenda span {{
            display: inline-block;
            padding: 0.2em 0.6em;
            border-radius: 6px;
            margin: 0 0.35em 0.35em 0;
        }}
        .frase {{ font-size: {px}px; margin: 0.15em 0; }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def esc(texto):
    return html.escape(str(texto), quote=True)


def clase_cabeza(encabezado, entra):
    if entra and encabezado == entra:
        return "col-entra"
    return ""


def clase_cuerpo(encabezados, fila, j, entra, sale):
    es_entra = entra is not None and j < len(encabezados) and encabezados[j] == entra
    es_sale = sale is not None and fila and fila[0] == sale
    if es_entra and es_sale:
        return "celda-pivote"
    if es_sale:
        return "fila-sale"
    if es_entra:
        return "col-entra"
    return ""


def tabla_html(encabezados, filas, entra=None, sale=None):
    cabeza = "".join(f"<th class='{clase_cabeza(nombre, entra)}'>{esc(nombre)}</th>" for nombre in encabezados)
    cuerpo = []
    for fila in filas:
        celdas = "".join(
            f"<td class='{clase_cuerpo(encabezados, fila, j, entra, sale)}'>{esc(valor)}</td>"
            for j, valor in enumerate(fila)
        )
        cuerpo.append(f"<tr>{celdas}</tr>")
    return f"<div class='tabla-scroll'><table class='tabla-gm'><tr>{cabeza}</tr>{''.join(cuerpo)}</table></div>"


def tarjeta(nombre, valor):
    return (
        f"<div class='tarjeta'><div class='nombre'>{esc(nombre)}</div>"
        f"<div class='valor'>{esc(valor)}</div></div>"
    )


def leyenda():
    st.markdown(
        """
        <div class="leyenda">
        <span class="col-entra">Columna que entra</span>
        <span class="fila-sale">Fila que sale</span>
        <span class="celda-pivote">Pivote</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def aplicar_datos(sentido, coeficientes, restricciones):
    if not 1 <= len(coeficientes) <= 8:
        raise ValueError("La pantalla acepta de 1 a 8 variables.")
    if not 1 <= len(restricciones) <= 12:
        raise ValueError("La pantalla acepta de 1 a 12 restricciones.")
    st.session_state.sentido_ui = "Maximizar" if sentido == "max" else "Minimizar"
    st.session_state.n_vars = len(coeficientes)
    st.session_state.n_rest = len(restricciones)
    for j, coef in enumerate(coeficientes):
        st.session_state[f"c_{j}"] = str(coef)
    for j in range(len(coeficientes), 8):
        st.session_state[f"c_{j}"] = "0"
    for i, (coefs, rel, b) in enumerate(restricciones):
        for j, coef in enumerate(coefs):
            st.session_state[f"a_{i}_{j}"] = str(coef)
        for j in range(len(coefs), 8):
            st.session_state[f"a_{i}_{j}"] = "0"
        st.session_state[f"rel_{i}"] = rel
        st.session_state[f"b_{i}"] = str(b)
    st.session_state.resultado = None
    st.session_state.revisado = None
    st.session_state.error_revisado = None
    st.session_state.problema = None
    st.session_state.errores = []
    st.session_state.paso_idx = 0
    st.session_state.paso_revisado = 0


def aplicar(preset):
    aplicar_datos(preset["sentido"], preset["c"], preset["restricciones"])


def problema_escrito():
    n = int(st.session_state.n_vars)
    m = int(st.session_state.n_rest)
    sentido = "max" if st.session_state.sentido_ui == "Maximizar" else "min"
    coeficientes = [st.session_state.get(f"c_{j}", "0") for j in range(n)]
    restricciones = []
    for i in range(m):
        coefs = [st.session_state.get(f"a_{i}_{j}", "0") for j in range(n)]
        restricciones.append((coefs, st.session_state.get(f"rel_{i}", "<="), st.session_state.get(f"b_{i}", "0")))
    return sentido, coeficientes, restricciones


def leer_numero(texto, etiqueta, errores):
    texto = (texto or "").strip()
    if texto == "":
        errores.append(f"{etiqueta} está vacío.")
        return None
    try:
        return fraccion(texto)
    except (ValueError, ZeroDivisionError):
        errores.append(f"{etiqueta} no es un número: «{texto}».")
        return None


def leer_problema():
    errores = []
    n = int(st.session_state.n_vars)
    m = int(st.session_state.n_rest)
    sentido = "max" if st.session_state.sentido_ui == "Maximizar" else "min"
    c = []
    for j in range(n):
        c.append(leer_numero(st.session_state.get(f"c_{j}", ""), f"C de x{j + 1}", errores))
    restricciones = []
    for i in range(m):
        coefs = []
        for j in range(n):
            coefs.append(
                leer_numero(st.session_state.get(f"a_{i}_{j}", ""), f"R{i + 1}, coeficiente de x{j + 1}", errores)
            )
        b = leer_numero(st.session_state.get(f"b_{i}", ""), f"lado derecho de R{i + 1}", errores)
        rel = st.session_state.get(f"rel_{i}", "<=")
        if coefs and b is not None and all(coef is not None for coef in coefs):
            restricciones.append((coefs, rel, b))
    if errores:
        return None, errores
    try:
        return Problema(sentido, c, restricciones), []
    except ValueError as exc:
        return None, [str(exc)]


def resolver_en_pantalla(modo):
    problema, errores = leer_problema()
    st.session_state.errores = errores
    st.session_state.modo = modo
    if errores:
        st.session_state.resultado = None
        st.session_state.revisado = None
        st.session_state.problema = None
        return
    try:
        st.session_state.resultado = resolver(problema)
        st.session_state.problema = problema
        st.session_state.paso_idx = 0
    except ValueError as exc:
        st.session_state.errores = [str(exc)]
        st.session_state.resultado = None
        st.session_state.problema = None
        st.session_state.revisado = None
        return
    try:
        st.session_state.revisado = resolver_revisado(problema)
        st.session_state.error_revisado = None
        st.session_state.paso_revisado = 0
    except (ValueError, ZeroDivisionError) as exc:
        st.session_state.revisado = None
        st.session_state.error_revisado = str(exc)


def _de_a(piso, techo):
    izquierda = "sin límite" if piso is None else texto_valor(piso)
    derecha = "sin límite" if techo is None else texto_valor(techo)
    return f"{izquierda} a {derecha}"


def mostrar_tarjetas(pares):
    columnas = st.columns(min(4, len(pares)))
    for i, (nombre, valor) in enumerate(pares):
        columnas[i % len(columnas)].markdown(tarjeta(nombre, valor), unsafe_allow_html=True)


def mostrar_solucion(resultado):
    if resultado.estado == "optimo":
        st.success(resultado.mensaje)
    elif resultado.estado == "infactible":
        st.error(resultado.mensaje)
    elif resultado.estado == "no_acotado":
        st.warning(resultado.mensaje)
    else:
        st.error(resultado.mensaje)

    if resultado.z is not None:
        etiqueta = "Z máxima" if resultado.sentido == "max" else "Z mínima"
        pares = [(nombre, texto_valor(resultado.valores[nombre])) for nombre in resultado.grupos["x"]]
        pares.append((etiqueta, texto_valor(resultado.z)))
        mostrar_tarjetas(pares)

    holguras = resultado.grupos["holgura"] + resultado.grupos["exceso"]
    if holguras:
        st.markdown("**Holguras y excesos**")
        mostrar_tarjetas(
            [
                (
                    f"{nombre} ({'holgura' if nombre.startswith('s') else 'exceso'})",
                    texto_valor(resultado.valores[nombre]),
                )
                for nombre in holguras
            ]
        )

    if resultado.grupos["artificial"]:
        vivas = [nombre for nombre in resultado.grupos["artificial"] if resultado.valores[nombre] != 0]
        if vivas:
            st.markdown("**Artificiales que no salieron**")
            st.write(", ".join(f"{nombre} = {texto_valor(resultado.valores[nombre])}" for nombre in vivas))
        elif resultado.estado == "optimo":
            st.caption("Las artificiales quedaron en 0. El problema sí era factible.")


def frases(items, prefijo):
    lineas = []
    for item in items:
        lineas.append(f"<p class='frase'><b>{esc(prefijo(item))}.</b> {esc(item['frase'])}</p>")
    st.markdown("".join(lineas), unsafe_allow_html=True)


def mostrar_sensibilidad(resultado):
    if resultado.sensibilidad is None:
        st.info("No hay sensibilidad: este problema no tiene un óptimo del que leer rangos.")
        return
    st.markdown("**Precios sombra y rango de cada lado derecho**")
    filas = [
        [f"R{item['restriccion']}", texto_valor(item["precio"]), _de_a(item["piso"], item["techo"])]
        for item in resultado.sensibilidad["precios"]
    ]
    st.markdown(
        tabla_html(["Restricción", "Precio sombra", "b puede ir de"], filas),
        unsafe_allow_html=True,
    )
    frases(resultado.sensibilidad["precios"], lambda item: f"R{item['restriccion']}")
    st.markdown("**Costos reducidos y rango de cada coeficiente de Z**")
    filas = [
        [item["variable"], texto_valor(item["costo"]), _de_a(item["piso"], item["techo"])]
        for item in resultado.sensibilidad["costos"]
    ]
    st.markdown(
        tabla_html(["Variable", "Costo reducido", "Coeficiente puede ir de"], filas),
        unsafe_allow_html=True,
    )
    frases(resultado.sensibilidad["costos"], lambda item: item["variable"])
    if resultado.alerta_multiple:
        st.caption("Hay otro óptimo. Por eso un costo reducido vale 0 y ese coeficiente no puede subir.")
    if resultado.alerta_degenerada:
        st.caption("Hay degeneración. Por eso un lado derecho queda justo en un extremo de su rango.")


def filas_tablero(paso):
    filas = []
    for i, fila in enumerate(paso.tablero):
        nombre = paso.basicas[i] if i < len(paso.basicas) else "Z"
        filas.append([nombre, *fila])
    return ["básica", *paso.nombres], filas


def mostrar_paso(resultado):
    total = len(resultado.pasos) - 1
    indice = st.slider("Iteración", 0, total, key="paso_idx")
    paso = resultado.pasos[indice]
    st.markdown(f"**{paso.titulo}**")
    if indice == 0:
        st.markdown("**Forma estándar**")
        for linea in resultado.forma:
            st.write(linea)
        for nota in resultado.notas_forma:
            st.caption(nota)
    if paso.entra:
        leyenda()
    encabezados, filas = filas_tablero(paso)
    st.markdown(
        tabla_html(encabezados, filas, paso.entra, paso.sale),
        unsafe_allow_html=True,
    )
    if paso.entra and paso.sale:
        st.info(f"Entra {paso.entra}. Sale {paso.sale}. Pivote {paso.pivote}.")
        for linea in paso.razones:
            st.write(linea)
    elif paso.entra:
        st.warning(f"Entra {paso.entra}, pero ninguna fila tiene coeficiente positivo. No está acotado.")
        for linea in paso.razones:
            st.write(linea)
    if paso.nota:
        st.caption(paso.nota)


def mostrar_grafico(problema, resultado, tamano):
    if len(problema.c) != 2:
        st.info(
            f"Este problema tiene {len(problema.c)} variables. "
            "El método gráfico solo aplica con dos. El número de arriba sale del Gran M."
        )
        return
    fig, region = figura(problema, resultado, tamano)
    st.plotly_chart(fig, width="stretch")
    if region["vacia"]:
        st.warning("No hay puntos factibles para dibujar.")
    elif not region["acotada"]:
        st.warning("La región se sale del recuadro: el problema no está acotado en el plano.")
    elif region["segmento"]:
        st.caption("Con una igualdad, la región factible es un segmento, no un área.")


def _camino(pasos):
    return [(paso.entra, paso.sale) for paso in pasos]


def _pivotes(pasos):
    return [paso for paso in pasos if paso.entra and paso.sale]


def mostrar_comparacion(resultado, revisado, error):
    if error:
        st.error(f"El simplex revisado no pudo correr: {error}")
        return
    if revisado is None:
        st.info("Resuelve el problema para comparar los dos métodos.")
        return
    st.markdown(revisado.mensaje)
    if resultado.estado == revisado.estado and resultado.z == revisado.z:
        if resultado.estado == "optimo":
            pares = ", ".join(
                f"{nombre} = {texto_valor(resultado.valores[nombre])}" for nombre in resultado.grupos["x"]
            )
            st.success(f"Los dos métodos llegan a lo mismo: {pares}. Z = {texto_valor(resultado.z)}.")
        else:
            st.success("Los dos métodos dan el mismo aviso.")
    else:
        st.warning("Los dos métodos no quedaron en el mismo resultado. Revisa el problema.")
    gran = _pivotes(resultado.pasos)
    otro = _pivotes(revisado.pasos)
    st.write(f"La Gran M hace {len(gran)} pivotes. El simplex revisado hace {len(otro)} pivotes.")
    if _camino(resultado.pasos) == _camino(revisado.pasos):
        st.write("Entran y salen las mismas variables, en el mismo orden.")
    else:
        st.write("El camino de pivotes cambia. La cuenta de la solución es la que muestran los avisos de arriba.")
    total = len(revisado.pasos) - 1
    indice = st.slider("Iteración del simplex revisado", 0, total, key="paso_revisado")
    paso = revisado.pasos[indice]
    st.markdown(f"**{paso.titulo}**")
    if paso.entra:
        leyenda()
    st.markdown("**Variables básicas**")
    st.markdown(
        tabla_html(["básica", "valor"], [[nombre, valor] for nombre, valor in zip(paso.basicas, paso.valores)]),
        unsafe_allow_html=True,
    )
    st.markdown("**Inversa de la base**")
    st.markdown(
        tabla_html(
            ["básica", *[f"c{j + 1}" for j in range(len(paso.inversa[0]))]],
            [[nombre, *fila] for nombre, fila in zip(paso.basicas, paso.inversa)],
        ),
        unsafe_allow_html=True,
    )
    st.markdown("**Costos reducidos. Entra el más negativo.**")
    st.markdown(
        tabla_html(paso.nombres, [paso.costos], paso.entra, None),
        unsafe_allow_html=True,
    )
    if paso.entra and paso.sale:
        st.info(f"Entra {paso.entra}. Sale {paso.sale}. Pivote {paso.pivote}.")
        for linea in paso.razones:
            st.write(linea)
    elif paso.entra:
        st.warning(f"Entra {paso.entra}, pero ninguna fila la limita.")
        for linea in paso.razones:
            st.write(linea)
    if paso.nota:
        st.caption(paso.nota)


def boton_pdf(problema, resultado, revisado, clave):
    pdf = generar_pdf(problema, resultado, revisado)
    st.download_button(
        "Descargar el paso a paso en PDF",
        data=pdf,
        file_name="paso_a_paso.pdf",
        mime="application/pdf",
        key=clave,
    )


def marca(texto):
    st.markdown(f"<div class='marca'>{esc(texto)}</div>", unsafe_allow_html=True)


def fila_z(n):
    pesos = []
    for j in range(n):
        pesos.extend((1.5, 0.45))
        if j < n - 1:
            pesos.append(0.3)
    columnas = st.columns(pesos)
    k = 0
    for j in range(n):
        st.session_state.setdefault(f"c_{j}", "0")
        columnas[k].text_input(f"coeficiente de x{j + 1}", key=f"c_{j}", label_visibility="collapsed")
        k += 1
        with columnas[k]:
            marca(f"x{j + 1}")
        k += 1
        if j < n - 1:
            with columnas[k]:
                marca("+")
            k += 1


def fila_restriccion(i, n):
    pesos = [0.45]
    for j in range(n):
        pesos.extend((1.35, 0.4))
        if j < n - 1:
            pesos.append(0.28)
    pesos.extend((0.8, 1.15))
    columnas = st.columns(pesos)
    k = 0
    with columnas[k]:
        marca(f"R{i + 1}")
    k += 1
    st.session_state.setdefault(f"rel_{i}", "<=")
    st.session_state.setdefault(f"b_{i}", "0")
    for j in range(n):
        clave = f"a_{i}_{j}"
        st.session_state.setdefault(clave, "0")
        columnas[k].text_input(f"R{i + 1} x{j + 1}", key=clave, label_visibility="collapsed")
        k += 1
        with columnas[k]:
            marca(f"x{j + 1}")
        k += 1
        if j < n - 1:
            with columnas[k]:
                marca("+")
            k += 1
    columnas[k].selectbox(
        "Signo",
        ["<=", ">=", "="],
        key=f"rel_{i}",
        label_visibility="collapsed",
        format_func=lambda s: {"<=": "≤", ">=": "≥", "=": "="}[s],
    )
    k += 1
    columnas[k].text_input("b", key=f"b_{i}", label_visibility="collapsed")


def resumen_sombra(resultado):
    if resultado.sensibilidad is None:
        return
    st.markdown("**Si un lado derecho sube en 1**")
    frases(resultado.sensibilidad["precios"], lambda item: f"R{item['restriccion']}")


if "n_vars" not in st.session_state:
    aplicar(PRESETS[0])

pedida = st.session_state.pop("vista_pedida", None)
if pedida is not None:
    st.session_state.vista = pedida

encabezado, control = st.columns([4, 1])
with encabezado:
    st.markdown("## Programación lineal")
    st.caption("Sebastian Puerta y Victoria Giraldo, Optimización 2026-2")
with control:
    tamano = st.slider("Tamaño de letra", min_value=16, max_value=28, value=20, key="tamano_letra")
inyectar_estilo(tamano)

ejemplos = [preset["nombre"] for preset in PRESETS]
carga, boton = st.columns([3, 1])
with carga:
    elegido = st.selectbox("Ejemplo", ejemplos, index=0)
with boton:
    st.write("")
    st.write("")
    if st.button("Cargar ejemplo", type="primary"):
        aplicar(next(item for item in PRESETS if item["nombre"] == elegido))
        st.rerun()

with st.expander("Guardar o abrir"):
    archivo = st.file_uploader("Abrir un problema guardado", type=["json", "csv"])
    if archivo is not None:
        firma = hashlib.sha256(archivo.getvalue()).hexdigest()
        if firma != st.session_state.get("firma_archivo"):
            try:
                datos = desde_texto(archivo.getvalue().decode("utf-8-sig"), archivo.name)
                aplicar_datos(datos["sentido"], datos["c"], datos["restricciones"])
                st.session_state.firma_archivo = firma
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    sentido, coeficientes, restricciones = problema_escrito()
    bajar_json, bajar_csv = st.columns(2)
    bajar_json.download_button(
        "Guardar problema (JSON)",
        data=a_json(sentido, coeficientes, restricciones),
        file_name="problema.json",
        mime="application/json",
    )
    bajar_csv.download_button(
        "Guardar problema (CSV)",
        data=a_csv(sentido, coeficientes, restricciones),
        file_name="problema.csv",
        mime="text/csv",
    )

hay_resultado = st.session_state.get("resultado") is not None
with st.expander("Problema", expanded=not hay_resultado, key="con_resultado" if hay_resultado else "sin_resultado"):
    st.radio("Objetivo", ["Maximizar", "Minimizar"], horizontal=True, key="sentido_ui")
    c1, c2 = st.columns(2)
    c1.number_input("Variables", min_value=1, max_value=8, step=1, key="n_vars")
    c2.number_input("Restricciones", min_value=1, max_value=12, step=1, key="n_rest")
    n = int(st.session_state.n_vars)
    m = int(st.session_state.n_rest)
    st.markdown("**Z**")
    fila_z(n)
    st.markdown("**Restricciones**")
    for i in range(m):
        fila_restriccion(i, n)
    b1, b2 = st.columns(2)
    if b1.button("Solución directa", type="primary"):
        resolver_en_pantalla("directo")
        if st.session_state.get("resultado") is not None:
            st.session_state.vista_pedida = "Solución"
            st.rerun()
    if b2.button("Paso a paso"):
        resolver_en_pantalla("pasos")
        if st.session_state.get("resultado") is not None:
            st.session_state.vista_pedida = "Paso a paso"
            st.rerun()

for error in st.session_state.get("errores") or []:
    st.error(error)

resultado = st.session_state.get("resultado")
problema = st.session_state.get("problema")
if resultado is not None and problema is not None:
    st.session_state.setdefault("vista", "Solución")
    vista = st.radio(
        "Vista",
        ["Solución", "Paso a paso", "Gráfica", "Sensibilidad"],
        horizontal=True,
        key="vista",
        label_visibility="collapsed",
    )
    if vista == "Solución":
        mostrar_solucion(resultado)
        resumen_sombra(resultado)
        boton_pdf(problema, resultado, st.session_state.get("revisado"), "pdf_solucion")
    elif vista == "Paso a paso":
        mostrar_paso(resultado)
        st.divider()
        st.markdown("**Comparar con el simplex revisado**")
        mostrar_comparacion(resultado, st.session_state.get("revisado"), st.session_state.get("error_revisado"))
    elif vista == "Gráfica":
        mostrar_grafico(problema, resultado, tamano)
    else:
        mostrar_sensibilidad(resultado)
