"""Bandeja de Windows. Las dependencias gráficas se cargan al iniciar."""
import asyncio
import os
from threading import Thread

_ESTADOS = {
    "desvinculado": "Desvinculado",
    "conectando": "Conectando",
    "conectado": "Conectado",
    "reconectando": "Reconectando",
    "pausado": "Pausado",
    "reemplazado": "Otra instancia está conectada",
    "error": "Revisá el log",
}


def iniciar(canal, archivo_log):
    import pystray
    from PIL import Image, ImageDraw

    imagen = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    dibujo = ImageDraw.Draw(imagen)
    dibujo.rounded_rectangle((3, 3, 61, 61), radius=14, fill="#183449")
    dibujo.line([(20, 34), (29, 43), (46, 24)], fill="#eef8ff", width=6)

    def cambiar_pausa(icono, item):
        canal.pausar(not canal.pausado)
        icono.update_menu()

    def abrir_log(icono, item):
        os.startfile(str(archivo_log))

    def salir(icono, item):
        canal.detener()
        icono.stop()

    menu = pystray.Menu(
        pystray.MenuItem(lambda _: _ESTADOS[canal.estado], None, enabled=False),
        pystray.MenuItem(lambda _: "Reanudar" if canal.pausado else "Pausar", cambiar_pausa,
                         enabled=lambda _: canal.estado in ("conectado", "pausado", "reconectando")),
        pystray.MenuItem("Abrir log", abrir_log),
        pystray.MenuItem("Salir", salir),
    )
    icono = pystray.Icon("GSP-Conector", imagen, f"GSP · {_ESTADOS[canal.estado]}", menu)

    def actualizar(estado):
        icono.title = f"GSP · {_ESTADOS[estado]}"
        icono.update_menu()

    def ejecutar():
        try:
            asyncio.run(canal.ejecutar())
        except Exception as error:
            canal.log.error("Falló el conector (%s).", type(error).__name__)
            canal._publicar("error")

    canal.al_cambiar = actualizar
    hilo = Thread(target=ejecutar, name="gsp-canal", daemon=True)

    def preparar(icono):
        icono.visible = True
        hilo.start()

    try:
        icono.run(setup=preparar)
    finally:
        canal.detener()
        if hilo.ident is not None:
            hilo.join(timeout=10)
