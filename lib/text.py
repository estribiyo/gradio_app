import logging
import re

from num2words import num2words

from lib.config import MESES, SIGLAS, LETRAS

logger = logging.getLogger(__name__)

ROMAN_NUMERALS = {
    "M": 1000,
    "CM": 900,
    "D": 500,
    "CD": 400,
    "C": 100,
    "XC": 90,
    "L": 50,
    "XL": 40,
    "X": 10,
    "IX": 9,
    "V": 5,
    "IV": 4,
    "I": 1,
}

ROMAN_TO_ORDINAL = {
    1: "Primero",
    2: "Segundo",
    3: "Tercero",
    4: "Cuarto",
    5: "Quinto",
    6: "Sexto",
    7: "Séptimo",
    8: "Octavo",
    9: "Noveno",
    10: "Décimo",
    11: "Undécimo",
    12: "Duodécimo",
    13: "Decimotercero",
    14: "Decimocuarto",
    15: "Decimoquinto",
    16: "Decimosexto",
    17: "Decimoséptimo",
    18: "Decimoctavo",
    19: "Decimonoveno",
    20: "Vigésimo",
}


def roman_to_int(roman):
    i, total = 0, 0
    roman = roman.upper()
    while i < len(roman):
        if i + 1 < len(roman) and roman[i : i + 2] in ROMAN_NUMERALS:
            total += ROMAN_NUMERALS[roman[i : i + 2]]
            i += 2
        elif roman[i] in ROMAN_NUMERALS:
            total += ROMAN_NUMERALS[roman[i]]
            i += 1
        else:
            return None  # Not a valid Roman numeral
    return total


def hacer_texto_legible(texto: str) -> str:
    """
    Procesa un texto para convertir números a palabras, manejando fechas,
    rangos, fracciones, artículos y nomenclatura técnica.
    :param texto:
    :return:
    """

    # 1. Procesar Fechas (DD/MM/AAAA)
    def reemplazar_fecha(match):
        dia_str, mes_str, anio_str = match.groups()
        dia_palabras = num2words(int(dia_str), lang="es")
        mes_palabras = MESES[int(mes_str)]
        anio_palabras = num2words(int(anio_str), lang="es")
        return f"{dia_palabras} de {mes_palabras} de {anio_palabras}"

    texto = re.sub(r"(\d{1,2})/(\d{1,2})/(\d{2,4})", reemplazar_fecha, texto)

    # 2. Procesar Rangos (7-9)
    def reemplazar_rango(match):
        num1_str, num2_str = match.groups()
        num1_palabras = num2words(int(num1_str), lang="es")
        num2_palabras = num2words(int(num2_str), lang="es")
        return f"{num1_palabras} a {num2_palabras}"

    texto = re.sub(r"\b(\d+)-(\d+)\b", reemplazar_rango, texto)

    # 3. Procesar Fracciones (7/9, 1/5)
    def reemplazar_fraccion(match):
        numerador_str, denominador_str = match.groups()
        numerador_palabras = num2words(int(numerador_str), lang="es")

        # Para el denominador, num2words tiene soporte para ordinales y fracciones
        denominador_num = int(denominador_str)
        if denominador_num == 2:
            denominador_palabras = "medio"
        elif denominador_num == 3:
            denominador_palabras = "tercio"
        elif 10 >= denominador_num > 1:
            denominador_palabras = (
                num2words(denominador_num, lang="es", to="ordinal") + "s"
            )
        else:
            denominador_palabras = (
                num2words(denominador_num, lang="es", to="ordinal") + "avos"
            )

        return f"{numerador_palabras} {denominador_palabras}"

    texto = re.sub(r"\b(\d{1,2})/(\d{1,2})\b", reemplazar_fraccion, texto)

    # 4. Procesar Leyes, Decretos y Nomenclatura Técnica (Real Decreto 1112/2018, BOE-A-2018-12699)
    # Se añade Ley y Decreto al patrón de búsqueda
    def reemplazar_decreto(match):
        tipo_decreto = match.group(1)
        numero_str = match.group(2)
        anio_str = match.group(3)

        numero_palabras = num2words(int(numero_str), lang="es")
        anio_palabras = num2words(int(anio_str), lang="es")

        return f"{tipo_decreto}{numero_palabras} barra {anio_palabras}"

    # Este patrón busca "Real Decreto", "Ley Orgánica", "Decreto" o "Orden"
    # seguido de un número, una barra y un año.
    patron_decreto = (
        r"(?i)(Real Decreto|Ley Orgánica|Decreto|Orden|Ley)\s+(\d+)/(\d{4})"
    )
    texto = re.sub(patron_decreto, reemplazar_decreto, texto)

    # 5. Procesar Artículos (Art. 56.1, Artículo 56.1)
    def reemplazar_articulo(match):
        numero_str = match.group(2)
        if numero_str.endswith("."):
            numero_str = numero_str[:-1]
        if "." in numero_str:
            logger.info(numero_str.split("."))
            return f"Artículo {num2words(int(numero_str.split('.')[0]), lang='es')} punto {num2words(int(numero_str.split('.')[1]), lang='es')}"
        return f"Artículo {num2words(int(numero_str), lang='es')}"

    texto = re.sub(r"(?i)[Aa]rt(ículo)?\s+(\d+\.?\d*)", reemplazar_articulo, texto)

    # 6. Procesar Años (cuatro cifras, típicamente 1000–2099)
    def reemplazar_anio(match):
        anio_str = match.group(0)
        return num2words(int(anio_str), lang="es")

    # Esto se aplica solo si parece un año (1000–2099)
    texto = re.sub(r"\b(1[0-9]{3}|20[0-9]{2})\b", reemplazar_anio, texto)

    # 6. Procesar Números Formateados (con puntos y comas)
    def reemplazar_numero_formato(match):
        numero_str = match.group(0)

        # Elimina los puntos como separadores de miles
        numero_str = numero_str.replace(".", "")

        # Reemplaza la coma por ' coma ' para una conversión más natural
        if "," in numero_str:
            partes = numero_str.split(",")
            entero = num2words(int(partes[0]), lang="es")
            decimal = num2words(int(partes[1]), lang="es")
            return f"{entero} coma {decimal}"
        else:
            return num2words(int(numero_str), lang="es")

    texto = re.sub(
        r"(?<![a-zA-Z])\b(\d{1,3}(?:\.\d{3})*(?:,\d+)?)\b(?![a-zA-Z])",
        reemplazar_numero_formato,
        texto,
    )

    # 7a. Pasar secuencias de mayúsculas a minúsculas (títulos)
    def reemplazar_mayusculas(match):
        return match.group(0).lower()

    # Dos o más palabras en mayúsculas consecutivas
    texto = re.sub(
        r"(?:\b[A-ZÁÉÍÓÚÜÑ]{2,}\b\s+){2,}\b[A-ZÁÉÍÓÚÜÑ]{2,}\b",
        reemplazar_mayusculas,
        texto,
    )

    # 7b. Procesar Siglas
    def reemplazar_sigla(match):
        sigla = match.group(0)
        if sigla in SIGLAS:
            return SIGLAS[sigla]
        return deletrear_sigla(sigla)

    texto = re.sub(r"\b[A-ZÁÉÍÓÚÜÑ]{2,4}\b", reemplazar_sigla, texto)

    return texto


def deletrear_sigla(sigla: str) -> str:
    return " ".join(LETRAS.get(ch.upper(), ch) for ch in sigla)


def replace_roman_numerals_with_ordinals(text):
    def repl(match):
        roman = match.group(1)
        punctuation = match.group(2) or ""
        value = roman_to_int(roman)
        if value is None or value not in ROMAN_TO_ORDINAL:
            return match.group(0)
        return ROMAN_TO_ORDINAL[value] + punctuation

    # Only full words that look like Roman numerals, optionally followed by punctuation
    pattern = re.compile(
        r"\b(M{0,4}(CM|CD|D?C{0,3})?(XC|XL|L?X{0,3})?(IX|IV|V?I{0,3}))\b([.,;:]?)",
        re.IGNORECASE,
    )
    return pattern.sub(repl, text)
