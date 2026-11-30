"""Selecciona una de las dos representaciones de la página de inicio."""
from fastapi import HTTPException


def representacion_inicio(accept: str) -> str:
    rangos = []
    for elemento in (accept or '*/*').lower().split(','):
        tipo, *parametros = elemento.strip().split(';')
        calidad = 1.0
        for parametro in parametros:
            nombre, _, valor = parametro.strip().partition('=')
            if nombre == 'q':
                try:
                    calidad = float(valor)
                except ValueError:
                    calidad = 0
        if 0 <= calidad <= 1:
            rangos.append((tipo.strip(), calidad))

    def preferencia(tipo):
        # El valor más específico prevalece: text/html;q=0 prevalece sobre */*;q=1.
        familia = tipo.split('/')[0] + '/*'
        for patron in (tipo, familia, '*/*'):
            valores = [calidad for rango, calidad in rangos if rango == patron]
            if valores:
                return max(valores)
        return 0

    # La entrega anterior respondía JSON a los clientes sin preferencia explícita.
    opciones = ('application/json', 'text/html')
    elegida = max(opciones, key=preferencia)
    if preferencia(elegida) == 0:
        raise HTTPException(406, 'Formatos disponibles: text/html y application/json.', headers={'Vary': 'Accept'})
    return elegida
