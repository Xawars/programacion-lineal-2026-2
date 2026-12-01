"""PDF del paso a paso. La Gran M va primero. El simplex revisado va después."""

from pathlib import Path

from fpdf import FPDF

try:
    from .gran_m import texto_valor
except ImportError:
    from gran_m import texto_valor

_ARIAL = Path(r"C:\Windows\Fonts\arial.ttf")
_ARIAL_NEGRA = Path(r"C:\Windows\Fonts\arialbd.ttf")


def generar_pdf(problema, resultado, revisado=None) -> bytes:
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_font("Arial", "", str(_ARIAL))
    pdf.add_font("Arial", "B", str(_ARIAL_NEGRA))
    pdf.add_page()
    _titulo(pdf, "Paso a paso. Método de la Gran M")
    _parrafo(pdf, "Sebastian Puerta y Victoria Giraldo. Optimización 2026-2.")
    _parrafo(pdf, _enunciado(problema))
    _parrafo(pdf, resultado.mensaje)
    if resultado.z is not None:
        piezas = [
            f"{nombre} = {texto_valor(resultado.valores[nombre])}"
            for nombre in resultado.grupos["x"]
        ]
        etiqueta = "Z máxima" if resultado.sentido == "max" else "Z mínima"
        piezas.append(f"{etiqueta} = {texto_valor(resultado.z)}")
        _parrafo(pdf, "   ".join(piezas), negra=True)
    _subtitulo(pdf, "Forma estándar")
    for linea in resultado.forma:
        _parrafo(pdf, linea)
    for nota in resultado.notas_forma:
        _parrafo(pdf, nota)
    for paso in resultado.pasos:
        _tablero(pdf, paso)
    if revisado is not None:
        pdf.add_page()
        _titulo(pdf, "El mismo problema con el simplex revisado")
        _parrafo(
            pdf,
            "Este método no reescribe el tablero completo. En cada paso muestra la inversa de la base, "
            "las variables básicas y los costos reducidos. Entra el costo más negativo.",
        )
        _parrafo(pdf, revisado.mensaje)
        for paso in revisado.pasos:
            _revisado(pdf, paso)
    return bytes(pdf.output())


def _enunciado(problema):
    sentido = "Maximizar" if problema.sentido == "max" else "Minimizar"
    terminos = " + ".join(
        f"{texto_valor(coef)} x{j + 1}" for j, coef in enumerate(problema.c)
    )
    reglas = []
    for i, (coefs, rel, b) in enumerate(problema.restricciones, start=1):
        izquierda = " + ".join(
            f"{texto_valor(coef)} x{j + 1}" for j, coef in enumerate(coefs)
        )
        signo = {"<=": "≤", ">=": "≥", "=": "="}[rel]
        reglas.append(f"R{i}: {izquierda} {signo} {texto_valor(b)}")
    return f"{sentido} Z = {terminos}. " + " ".join(reglas)


def _titulo(pdf, texto):
    pdf.set_font("Arial", "B", 16)
    pdf.multi_cell(0, 8, texto, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)


def _subtitulo(pdf, texto):
    pdf.ln(2)
    pdf.set_font("Arial", "B", 13)
    pdf.multi_cell(0, 7, texto, new_x="LMARGIN", new_y="NEXT")


def _parrafo(pdf, texto, negra=False):
    pdf.set_font("Arial", "B" if negra else "", 11)
    pdf.multi_cell(0, 6, texto, new_x="LMARGIN", new_y="NEXT")


def _espacio(pdf, alto):
    if pdf.get_y() + alto > 196:
        pdf.add_page()


def _tablero(pdf, paso):
    encabezados = ["básica", *paso.nombres]
    filas = []
    for i, fila in enumerate(paso.tablero):
        nombre = paso.basicas[i] if i < len(paso.basicas) else "Z"
        filas.append([nombre, *fila])
    _subtitulo(pdf, paso.titulo)
    _rejilla(pdf, encabezados, filas, paso.entra, paso.sale)
    if paso.entra and paso.sale:
        _parrafo(pdf, f"Entra {paso.entra}. Sale {paso.sale}. Pivote {paso.pivote}.")
    elif paso.entra:
        _parrafo(pdf, f"Entra {paso.entra}, pero ninguna fila tiene coeficiente positivo. No está acotado.")
    for linea in paso.razones:
        _parrafo(pdf, linea)
    if paso.nota:
        _parrafo(pdf, paso.nota)


def _revisado(pdf, paso):
    _subtitulo(pdf, paso.titulo)
    _parrafo(pdf, "Variables básicas")
    _rejilla(pdf, ["básica", "valor"], [[nombre, valor] for nombre, valor in zip(paso.basicas, paso.valores)], None, None)
    _parrafo(pdf, "Inversa de la base")
    _rejilla(
        pdf,
        ["básica", *[f"c{j + 1}" for j in range(len(paso.inversa[0]))]],
        [[nombre, *fila] for nombre, fila in zip(paso.basicas, paso.inversa)],
        None,
        None,
    )
    _parrafo(pdf, "Costos reducidos. Entra el más negativo.")
    _rejilla(pdf, paso.nombres, [paso.costos], paso.entra, None)
    if paso.entra and paso.sale:
        _parrafo(pdf, f"Entra {paso.entra}. Sale {paso.sale}. Pivote {paso.pivote}.")
    elif paso.entra:
        _parrafo(pdf, f"Entra {paso.entra}, pero ninguna fila la limita.")
    for linea in paso.razones:
        _parrafo(pdf, linea)
    if paso.nota:
        _parrafo(pdf, paso.nota)


def _rejilla(pdf, encabezados, filas, entra, sale):
    columnas = len(encabezados)
    ancho = 273 / columnas
    mas_largo = max(len(str(texto)) for fila in [encabezados, *filas] for texto in fila)
    letra = 11
    while letra > 7 and mas_largo * letra * 0.42 > ancho:
        letra -= 1
    alto = 7
    _espacio(pdf, alto * (len(filas) + 2))
    pdf.set_font("Arial", "B", letra)
    for j, texto in enumerate(encabezados):
        _celda(pdf, texto, ancho, alto, _color_cabeza(encabezados, j, entra))
    pdf.ln(alto)
    pdf.set_font("Arial", "", letra)
    for fila in filas:
        for j, texto in enumerate(fila):
            _celda(pdf, str(texto), ancho, alto, _color_cuerpo(encabezados, fila, j, entra, sale))
        pdf.ln(alto)
    pdf.ln(1)


def _color_cabeza(encabezados, j, entra):
    if entra and j < len(encabezados) and encabezados[j] == entra:
        return (255, 224, 138)
    return (243, 240, 232)


def _color_cuerpo(encabezados, fila, j, entra, sale):
    es_entra = entra is not None and j < len(encabezados) and encabezados[j] == entra
    es_sale = sale is not None and fila and fila[0] == sale
    if es_entra and es_sale:
        return (239, 154, 74)
    if es_sale:
        return (200, 230, 201)
    if es_entra:
        return (255, 236, 179)
    return (255, 255, 255)


def _celda(pdf, texto, ancho, alto, color):
    pdf.set_fill_color(*color)
    pdf.cell(ancho, alto, texto, border=1, align="C", fill=True)
