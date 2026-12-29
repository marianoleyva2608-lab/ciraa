"""Sesion unica de CIRA: al entrar a la app se guarda una cookie firmada y los
demas modulos ya no vuelven a pedir el PIN.

La cookie es HttpOnly (el navegador no la deja leer por scripts) y no contiene
el PIN. Deja de servir a los 30 dias, al salir, o si se cambia el PIN.
"""
import hashlib
import hmac

from itsdangerous import BadSignature, URLSafeTimedSerializer   # viene con Flask

COOKIE = 'cira_sesion'
DURACION = 30 * 24 * 3600


class Sesion:
    def __init__(self, secreto):
        # Sin secreto en el servidor no se emiten ni aceptan sesiones
        self._s = URLSafeTimedSerializer(secreto, salt='cira-sesion-v1') if secreto else None

    @staticmethod
    def _huella(pin_hash):
        return hashlib.sha256(('cira-sesion:' + (pin_hash or '')).encode()).hexdigest()[:32]

    def poner(self, resp, email, pin_hash, https):
        if self._s:
            resp.set_cookie(COOKIE, self._s.dumps({'e': email, 'h': self._huella(pin_hash)}),
                            max_age=DURACION, httponly=True, samesite='Lax', secure=https, path='/')
        return resp

    @staticmethod
    def quitar(resp):
        resp.delete_cookie(COOKIE, path='/')
        return resp

    def leer(self, valor):
        """{'e': email, 'h': huella} o None si falta, vencio o fue alterada."""
        if not self._s or not valor:
            return None
        try:
            d = self._s.loads(valor, max_age=DURACION)
        except BadSignature:
            return None
        return d if isinstance(d, dict) and d.get('e') and d.get('h') else None

    def vigente(self, datos, pin_hash):
        return hmac.compare_digest(datos['h'], self._huella(pin_hash))
