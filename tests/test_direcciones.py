"""Estandarización de direcciones al formato del catastro (abreviaturas oficiales, CASA = CA)."""
from modulos import direcciones as D


def test_carrera_con_torre_y_apartamento():
    t = "CARRERA 54 D NO. 200-54 TORRE 3 APTO 402"
    assert D.principal(t) == "KR 54 D 200 54"
    assert D.complemento(t) == "TO 3 AP 402"


def test_casa_se_abrevia_ca():
    assert D.complemento("Calle 10 # 5-20 casa 2") == "CA 2"


def test_bis_se_conserva():
    assert D.principal("KR 7 BIS A 45 12") == "KR 7 BIS A 45 12"
