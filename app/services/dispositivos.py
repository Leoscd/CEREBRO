"""Vinculación de una PC y autenticación de su dispositivo."""
import hmac
import re
import secrets
from hashlib import sha256

from app import config

ALFABETO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")
_CAMPOS = "id, empresa_id, usuario_id, nombre, capacidades, creado_en, ultimo_contacto_en, revocado_en"


def _hash_codigo(codigo):
    return hmac.new(config.SECRET_KEY.encode(), f"vinculacion:{codigo}".encode(), sha256).hexdigest()


def generar_codigo(db, usuario):
    while True:
        codigo = "".join(secrets.choice(ALFABETO) for _ in range(8))
        agregado = db.execute(
            """INSERT INTO codigos_vinculacion (codigo_hash, empresa_id, usuario_id)
               VALUES (%s, %s, %s) ON CONFLICT DO NOTHING RETURNING codigo_hash""",
            (_hash_codigo(codigo), usuario["empresa_id"], usuario["id"]),
        ).fetchone()
        if agregado:
            return codigo


def canjear(db, codigo, nombre):
    # UPDATE toma el código en un solo paso aunque dos solicitudes lleguen juntas.
    codigo = codigo.strip().upper()
    if len(codigo) != 8 or any(c not in ALFABETO for c in codigo):
        return None
    dueno = db.execute(
        """UPDATE codigos_vinculacion c SET usado_en=now()
           WHERE c.codigo_hash=%s AND c.usado_en IS NULL AND c.vence_en > clock_timestamp()
             AND EXISTS (SELECT 1 FROM usuarios u WHERE u.empresa_id=c.empresa_id
                         AND u.id=c.usuario_id AND u.activo)
           RETURNING c.empresa_id, c.usuario_id""",
        (_hash_codigo(codigo),),
    ).fetchone()
    if dueno is None:
        return None
    token = secrets.token_urlsafe(32)
    dispositivo = db.execute(
        """INSERT INTO dispositivos (empresa_id, usuario_id, nombre, token_hash)
           VALUES (%s, %s, %s, %s) RETURNING id""",
        (dueno["empresa_id"], dueno["usuario_id"], nombre, sha256(token.encode()).hexdigest()),
    ).fetchone()
    return token, dueno | dispositivo


def autenticar(db, authorization):
    esquema, _, token = authorization.partition(" ")
    if esquema.lower() != "bearer" or not _TOKEN.fullmatch(token):
        return None
    return db.execute(
        f"""UPDATE dispositivos d SET ultimo_contacto_en=now()
            WHERE d.token_hash=%s AND d.revocado_en IS NULL
              AND EXISTS (SELECT 1 FROM usuarios u WHERE u.empresa_id=d.empresa_id
                          AND u.id=d.usuario_id AND u.activo)
            RETURNING {_CAMPOS}""",
        (sha256(token.encode()).hexdigest(),),
    ).fetchone()


def listar(db, usuario):
    return db.execute(
        f"""SELECT {_CAMPOS} FROM dispositivos
             WHERE empresa_id=%s AND usuario_id=%s ORDER BY creado_en DESC, id DESC""",
        (usuario["empresa_id"], usuario["id"]),
    ).fetchall()


def revocar(db, usuario, dispositivo_id):
    return db.execute(
        """UPDATE dispositivos SET revocado_en=now()
           WHERE empresa_id=%s AND usuario_id=%s AND id=%s AND revocado_en IS NULL
           RETURNING id""",
        (usuario["empresa_id"], usuario["id"], dispositivo_id),
    ).fetchone()
