"""Comentarios vinculados a versiones y visibilidad por hilo."""
import pytest

from tests.conftest import csrf_de
from tests.test_subida import directorio_almacen as directorio_almacen
from tests.test_visor import crear_archivo as crear_archivo


def enviar(web, usuario, ruta, **datos):
    return web.post(ruta, headers={"X-CSRF": csrf_de(usuario)}, json=datos)


@pytest.fixture()
def pdf(crear_archivo):
    web, ruta = crear_archivo("plano.pdf", b"%PDF-1.7", "application/pdf")
    return web, ruta + "/comentarios"


def test_hilos(pdf, mundo, db):
    web, url = pdf
    u = mundo["ana"]
    assert web.post(url, json={"texto": "x", "version": 1}).status_code == 403
    assert enviar(web, u, url, texto="x", version=2).status_code == 404
    assert enviar(web, u, url, texto="uno", version=1).is_success
    punto = dict(tipo="pdf", pagina=2, x=0, y=1)
    assert enviar(web, u, url, texto="dos", version=1, ancla=punto).is_success
    hilos = web.get(url).json()
    assert [h["numero"] for h in hilos] == [1, 2]
    assert hilos[1]["ancla"] == punto
    hilo = f"{url}/{hilos[0]['id']}"
    assert enviar(web, u, hilo + "/responder", texto="respuesta").is_success
    for resuelto in (True, False):
        assert enviar(web, u, hilo + "/resolver").is_success
        primero = web.get(url).json()[0]
        assert bool(primero["resuelto_en"]) == resuelto
    assert primero["respuestas"][0]["texto"] == "respuesta"
    assert enviar(web, u, f"{url}/{primero['respuestas'][0]['id']}/responder", texto="x").status_code == 404
    avisos = db.execute("SELECT usuario_id FROM notificaciones WHERE enlace=%s",
                        (url.removesuffix("/comentarios") + "#comentarios",)).fetchall()
    assert {a["usuario_id"] for a in avisos} == {mundo["admin_a"]["id"]}
    assert web.post(url.removesuffix("/comentarios") + "/versiones", data={"csrf": csrf_de(u)},
                    files={"archivo": ("plano.pdf", b"%PDF-2")}).status_code == 303
    assert web.get(url).json()[0]["anterior"]


@pytest.mark.parametrize("ancla", [
    dict(tipo="plano", x=500000.25, y=-3),
    dict(tipo="modelo", punto=[-2, 3.5, 4], elemento="0jkzvVQyL2fB2GyZNvGexr"),
    dict(tipo="modelo", punto=[1, 0, 0], elemento=None),
])
def test_coordenadas_del_dibujo(pdf, mundo, ancla):
    web, url = pdf
    assert enviar(web, mundo["ana"], url, texto="Marca", version=1, ancla=ancla).is_success
    assert web.get(url).json()[0]["ancla"] == ancla


def test_resaltado(pdf, mundo):
    web, url = pdf
    ruta = url.removesuffix("/comentarios") + "/contenido"
    antes = web.get(ruta).content
    rect = [.1, .2, .3, .4]
    for rects in ([], [rect]*51, [[0, 0, 0, .2]], [[.9, .1, .2, .2]], [[0, 0, 1, "NaN"]]):
        a = dict(tipo="pdf", pagina=2, rects=rects)
        assert enviar(web, mundo["ana"], url, texto="x", version=1, ancla=a).status_code == 422
    a = dict(tipo="pdf", pagina=2, rects=[rect])
    assert enviar(web, mundo["ana"], url, texto="x", version=1, ancla=a).is_success
    assert web.get(url).json()[0]["ancla"] == a
    assert web.get(ruta).content == antes


def test_validacion(pdf, mundo):
    web, url = pdf
    for ancla in ({"tipo": "otro"}, dict(tipo="imagen", x=1.2, y=0), dict(tipo="imagen", x=False, y=1),
                  dict(tipo="pdf", pagina=0, x=0, y=0), dict(tipo="plano", x=2, y=3, otra=0),
                  dict(tipo="modelo", punto=[1, 2], elemento=None)):
        assert enviar(web, mundo["ana"], url, texto="x", version=1, ancla=ancla).status_code == 422
    for texto in ("  ", "x" * 2001):
        assert enviar(web, mundo["ana"], url, texto=texto, version=1).status_code == 422
    r = web.post(url, headers={"X-CSRF": csrf_de(mundo["ana"]), "Content-Type": "application/json"},
                 content='{"texto":"x","version":1,"ancla":{"tipo":"plano","x":NaN,"y":0}}')
    assert r.status_code == 422


def test_aislamiento(pdf, mundo, como, db, crear_archivo):
    web, url = pdf
    db.execute("UPDATE archivos SET visible_cliente=true")
    db.commit()
    for visible in (False, True):
        assert enviar(web, mundo["ana"], url, texto="nota", version=1, visible_cliente=visible).is_success
    privado, publico = web.get(url).json()
    otro = crear_archivo("otro.txt", b"texto", "text/plain")[1] + "/comentarios"
    for usuario, base in (("admin_b", url), ("beto", url), ("ana", otro), ("cliente", url)):
        u = mundo[usuario]
        c = como(u["email"])
        if usuario in ("admin_b", "beto"):
            assert c.get(base).status_code == 404
            assert enviar(c, u, base, texto="x", version=1).status_code == 404
        for accion in ("resolver", "responder"):
            assert enviar(c, u, f"{base}/{privado['id']}/{accion}", texto="x").status_code == 404
    assert c.get(url).json() == [publico | {"puede_resolver": False}]
    hilo = f"{url}/{publico['id']}"
    assert enviar(c, u, hilo + "/responder", texto="sí").is_success
    assert enviar(c, u, hilo + "/resolver").status_code == 403
    assert enviar(c, u, url, texto="nuevo", version=1).is_success
    assert web.get(url).json()[-1]["visible_cliente"]
