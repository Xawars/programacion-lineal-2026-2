"""Simplex revisado sobre la misma forma estándar de la Gran M.

No reescribe el tablero completo. Guarda la inversa de la base, las básicas
y los costos reducidos. El signo es el del tablero: entra el más negativo.
"""

from dataclasses import dataclass, field
from fractions import Fraction

try:
    from .gran_m import Num, construir, texto_num, texto_valor
except ImportError:
    from gran_m import Num, construir, texto_num, texto_valor


@dataclass
class PasoRevisado:
    titulo: str
    basicas: list[str]
    valores: list[str]
    inversa: list[list[str]]
    costos: list[str]
    nombres: list[str]
    entra: str | None = None
    sale: str | None = None
    pivote: str | None = None
    razones: list[str] = field(default_factory=list)
    nota: str = ""


@dataclass
class ResultadoRevisado:
    estado: str
    mensaje: str
    z: Fraction | None
    valores: dict[str, Fraction]
    pasos: list[PasoRevisado]
    grupos: dict[str, list[str]]
    alerta_multiple: str | None = None
    alerta_degenerada: str | None = None


def _dot(fila, columna):
    acc = Num(0)
    for a, b in zip(fila, columna):
        acc = acc + a * b
    return acc


def _mat_vec(matriz, vector):
    return [_dot(fila, vector) for fila in matriz]


def _fila_mat(fila, matriz):
    columnas = len(matriz[0])
    return [_dot(fila, [matriz[i][j] for i in range(len(fila))]) for j in range(columnas)]


def _copiar_matriz(matriz):
    return [[Num(celda.a, celda.b) for celda in fila] for fila in matriz]


def resolver_revisado(problema) -> ResultadoRevisado:
    tablero, basicas, nombres, grupos, _forma, _notas, _col_inicial, _volteada = construir(problema)
    m = len(basicas)
    c_max = problema.c if problema.sentido == "max" else [-coef for coef in problema.c]
    costos_originales = []
    for nombre in nombres:
        if nombre.startswith("x"):
            costos_originales.append(Num(c_max[int(nombre[1:]) - 1]))
        elif nombre.startswith("a"):
            costos_originales.append(Num(0, -1))
        else:
            costos_originales.append(Num(0))

    columnas = [[tablero[i][j] for i in range(m)] for j in range(len(nombres))]
    lado = [tablero[i][-1] for i in range(m)]
    inversa = [[Num(1 if i == j else 0) for j in range(m)] for i in range(m)]
    base = list(basicas)
    indice = {nombre: j for j, nombre in enumerate(nombres)}

    pasos = []
    estado = "optimo"
    mensaje = ""
    degenerada = False
    notas_degenerada = []
    tope = 40
    fila = None

    for k in range(tope + 1):
        basicos = _mat_vec(inversa, lado)
        precios = _fila_mat([costos_originales[indice[nombre]] for nombre in base], inversa)
        reducidos = [_dot(precios, columna) - costos_originales[j] for j, columna in enumerate(columnas)]

        col = 0
        empate_entra = False
        for j in range(1, len(reducidos)):
            if reducidos[j].igual(reducidos[col]):
                empate_entra = True
                continue
            if reducidos[j].menor_que(reducidos[col]):
                col = j
                empate_entra = False

        entra = sale = pivote = None
        razones = []
        nota = ""
        if not reducidos[col].es_negativo():
            nota = (
                "En los costos reducidos ya no hay negativos. "
                "El método está en el óptimo de lo que se está maximizando."
            )
            col = None
        else:
            entra = nombres[col]
            if empate_entra:
                nota = "Hay empate en quién entra. Se elige la columna de más a la izquierda."
            actualizada = _mat_vec(inversa, columnas[col])
            mejor = None
            empates = []
            for i, coef in enumerate(actualizada):
                if not coef.es_positivo():
                    razones.append(
                        f"{base[i]}: no limita. En la columna de {entra} el coeficiente no es positivo."
                    )
                    continue
                razon = basicos[i].a / coef.a
                razones.append(
                    f"{base[i]}: {texto_num(basicos[i])} / {texto_num(coef)} = {texto_valor(razon)}"
                )
                if mejor is None or razon < mejor[0]:
                    mejor = (razon, i)
                    empates = [i]
                elif razon == mejor[0]:
                    empates.append(i)
            if mejor is None:
                estado = "no_acotado"
                mensaje = (
                    f"La variable {entra} quiere entrar, pero ningún renglón la limita. "
                    "La solución no está acotada: Z puede crecer sin fin."
                )
                nota = mensaje
            else:
                fila = mejor[1]
                sale = base[fila]
                pivote = texto_num(actualizada[fila])
                if len(empates) > 1:
                    degenerada = True
                    nombres_empate = ", ".join(base[i] for i in empates)
                    notas_degenerada.append(f"empate al salir entre {nombres_empate}")
                    extra = (
                        f" Empate en la razón mínima entre {nombres_empate}. "
                        f"Se elige {sale}. Hay degeneración."
                    )
                    nota = (nota + extra).strip()

        pasos.append(
            PasoRevisado(
                titulo="Base inicial" if k == 0 else f"Después del pivote {k}",
                basicas=list(base),
                valores=[texto_num(valor) for valor in basicos],
                inversa=[[texto_num(celda) for celda in fila_inv] for fila_inv in inversa],
                costos=[texto_num(costo) for costo in reducidos],
                nombres=list(nombres),
                entra=entra,
                sale=sale,
                pivote=pivote,
                razones=razones,
                nota=nota,
            )
        )
        if col is None or estado == "no_acotado":
            break
        if k == tope:
            estado = "ciclo"
            mensaje = "El método no paró en el límite de iteraciones. Revisa si hay un ciclo."
            break

        actualizada = _mat_vec(inversa, columnas[col])
        pivote_num = actualizada[fila]
        siguiente = _copiar_matriz(inversa)
        for i in range(m):
            for j in range(m):
                if i == fila:
                    siguiente[i][j] = inversa[i][j] / pivote_num
                else:
                    siguiente[i][j] = inversa[i][j] - (actualizada[i] / pivote_num) * inversa[fila][j]
        inversa = siguiente
        base[fila] = entra

    valores = {nombre: Fraction(0) for nombre in nombres}
    basicos = _mat_vec(inversa, lado)
    for i, nombre in enumerate(base):
        valores[nombre] = basicos[i].a

    z_max = Num(0)
    for i, nombre in enumerate(base):
        z_max = z_max + costos_originales[indice[nombre]] * basicos[i]

    artificial_viva = [
        nombre for nombre in grupos["artificial"] if valores[nombre] > 0
    ]
    if estado == "optimo" and (artificial_viva or z_max.b != 0):
        estado = "infactible"
        cuales = ", ".join(f"{nombre} = {texto_valor(valores[nombre])}" for nombre in artificial_viva)
        mensaje = (
            "No hay solución factible. Al terminar, todavía queda una artificial en la base"
            + (f" ({cuales})" if cuales else "")
            + ". Esa variable no existe en el problema real: solo servía para arrancar."
        )
        pasos[-1].nota = mensaje

    z = None
    alerta_multiple = None
    if estado == "optimo":
        z = z_max.a if problema.sentido == "max" else -z_max.a
        basicas_en_cero = [nombre for nombre in base if valores[nombre] == 0]
        if basicas_en_cero:
            degenerada = True
            notas_degenerada.append("básica en cero: " + ", ".join(basicas_en_cero))
        no_basicas = [
            nombre
            for nombre in nombres
            if nombre not in base and nombre not in grupos["artificial"]
        ]
        reducidos = pasos[-1].costos
        multiples = [
            nombres[j]
            for j, nombre in enumerate(nombres)
            if nombre in no_basicas and reducidos[j] in ("0", "-0")
        ]
        if multiples:
            alerta_multiple = (
                "Hay más de una solución óptima. "
                + ", ".join(multiples)
                + " no está en la base y tiene costo reducido 0: puede entrar sin cambiar Z."
            )
        mensaje = f"Óptimo encontrado. Z = {texto_valor(z)}."
        if alerta_multiple:
            mensaje += " " + alerta_multiple

    alerta_degenerada = None
    if degenerada and estado == "optimo":
        alerta_degenerada = "El problema es degenerado (" + "; ".join(notas_degenerada) + ")."
        mensaje += " " + alerta_degenerada
    if estado == "no_acotado":
        z = None

    return ResultadoRevisado(
        estado=estado,
        mensaje=mensaje,
        z=z,
        valores=valores,
        pasos=pasos,
        grupos=grupos,
        alerta_multiple=alerta_multiple,
        alerta_degenerada=alerta_degenerada,
    )
