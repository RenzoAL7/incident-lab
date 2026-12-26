"""Variables que recibe el modelo. v2: usa el área techada en vez del área total."""

ZONAS = {"Miraflores": 1.0, "Barranco": 0.8, "Lince": 0.35, "Comas": 0.0}


def variables(aviso):
    return [1.0, aviso["area_techada"], aviso["dormitorios"], ZONAS[aviso["distrito"]]]
