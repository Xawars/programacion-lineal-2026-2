"""Guarda y abre un problema en JSON o CSV. No resuelve."""

import csv
import io
import json

try:
    from .gran_m import fraccion, texto_valor
except ImportError:
    from gran_m import fraccion, texto_valor


def a_json(sentido, coeficientes, restricciones) -> str:
    datos = {
        "sentido": sentido,
        "c": [str(coef) for coef in coeficientes],
        "restricciones": [
            {
                "coeficientes": [str(coef) for coef in coefs],
                "signo": rel,
                "b": str(b),
            }
            for coefs, rel, b in restricciones
        ],
    }
    return json.dumps(datos, ensure_ascii=False, indent=2)


def a_csv(sentido, coeficientes, restricciones) -> str:
    salida = io.StringIO()
    writer = csv.writer(salida)
    writer.writerow(["sentido", sentido])
    writer.writerow(["c", *coeficientes])
    for coefs, rel, b in restricciones:
        writer.writerow(["R", *coefs, rel, b])
    return salida.getvalue()


def desde_texto(texto, nombre) -> dict:
    nombre = (nombre or "").lower()
    if nombre.endswith(".json"):
        return _desde_json(texto)
    if nombre.endswith(".csv"):
        return _desde_csv(texto)
    raise ValueError("El archivo tiene que ser .json o .csv.")


def _desde_json(texto) -> dict:
    try:
        datos = json.loads(texto)
    except json.JSONDecodeError as exc:
        raise ValueError(f"El JSON no se pudo leer: {exc.msg}.") from exc
    if not isinstance(datos, dict):
        raise ValueError("El JSON tiene que ser un problema, con sentido, c y restricciones.")
    sentido = datos.get("sentido")
    if sentido not in ("max", "min"):
        raise ValueError("El sentido tiene que ser max o min.")
    coeficientes = datos.get("c")
    filas = datos.get("restricciones")
    if not isinstance(coeficientes, list) or not coeficientes:
        raise ValueError("Faltan los coeficientes de Z.")
    if not isinstance(filas, list) or not filas:
        raise ValueError("Faltan las restricciones.")
    c = [_numero(coef, "un coeficiente de Z") for coef in coeficientes]
    restricciones = []
    for i, fila in enumerate(filas, start=1):
        if not isinstance(fila, dict):
            raise ValueError(f"La restricción {i} no tiene coeficientes, signo y b.")
        coefs = fila.get("coeficientes")
        rel = fila.get("signo")
        if rel not in ("<=", ">=", "="):
            raise ValueError(f"La restricción {i} tiene un signo que no es ≤, ≥ o =.")
        if not isinstance(coefs, list) or len(coefs) != len(c):
            raise ValueError(f"La restricción {i} no tiene {len(c)} coeficientes.")
        restricciones.append(
            (
                [_numero(coef, f"R{i}") for coef in coefs],
                rel,
                _numero(fila.get("b"), f"el lado derecho de R{i}"),
            )
        )
    return {"sentido": sentido, "c": c, "restricciones": restricciones}


def _desde_csv(texto) -> dict:
    filas = list(csv.reader(io.StringIO(texto)))
    filas = [[celda.strip() for celda in fila if celda.strip() != ""] for fila in filas]
    filas = [fila for fila in filas if fila]
    sentido = None
    coeficientes = None
    restricciones = []
    for fila in filas:
        marca = fila[0].lower()
        if marca == "sentido":
            sentido = fila[1] if len(fila) > 1 else ""
        elif marca == "c":
            coeficientes = fila[1:]
        elif marca == "r":
            if len(fila) < 3:
                raise ValueError("Una fila R necesita coeficientes, signo y lado derecho.")
            restricciones.append((fila[1:-2], fila[-2], fila[-1]))
        else:
            raise ValueError(f"No reconozco la fila que empieza por {fila[0]}.")
    if sentido not in ("max", "min"):
        raise ValueError("El CSV necesita una fila sentido,max o sentido,min.")
    if not coeficientes:
        raise ValueError("El CSV necesita una fila c con los coeficientes de Z.")
    if not restricciones:
        raise ValueError("El CSV necesita al menos una fila R.")
    c = [_numero(coef, "un coeficiente de Z") for coef in coeficientes]
    limpias = []
    for i, (coefs, rel, b) in enumerate(restricciones, start=1):
        if rel not in ("<=", ">=", "="):
            raise ValueError(f"La restricción {i} tiene un signo que no es ≤, ≥ o =.")
        if len(coefs) != len(c):
            raise ValueError(f"La restricción {i} no tiene {len(c)} coeficientes.")
        limpias.append(([_numero(coef, f"R{i}") for coef in coefs], rel, _numero(b, f"R{i}")))
    return {"sentido": sentido, "c": c, "restricciones": limpias}


def _numero(valor, etiqueta) -> str:
    if valor is None or str(valor).strip() == "":
        raise ValueError(f"{etiqueta} está vacío.")
    try:
        return texto_valor(fraccion(str(valor).strip())).split(" ")[0]
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError(f"{etiqueta} no es un número: {valor}.") from exc
