"""En-têtes de sécurité du navigateur : politique de contenu (CSP), permissions, référent.

Le jeton de session vit dans le navigateur : la CSP limite ce qu'un script injecté pourrait charger ou envoyer.
L'application est autonome (aucune ressource externe, aucun script en ligne) ; seuls les styles en ligne sont
admis, car l'interface en pose (attributs style). Les fichiers affichés par l'application (PDF, images) passent par des
adresses `blob:`. La politique est posée sur les pages HTML ; la désactivation d'urgence est SIGRH_CSP=false.
"""

from django.conf import settings

CSP = "; ".join([
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob:",
    "font-src 'self' data:",
    "connect-src 'self' ws: wss: blob:",
    "media-src 'self' blob:",
    "frame-src 'self' blob:",
    "object-src 'self' blob:",
    "worker-src 'self' blob:",
    "manifest-src 'self'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'self'",
])
PERMISSIONS = "camera=(), microphone=(), geolocation=(), payment=(), usb=(), interest-cohort=()"


class EnTetesSecurite:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        reponse = self.get_response(request)
        reponse.headers.setdefault("Permissions-Policy", PERMISSIONS)
        reponse.headers.setdefault("Referrer-Policy", "same-origin")
        reponse.headers.setdefault("X-Content-Type-Options", "nosniff")
        if settings.CSP_ACTIVE and reponse.headers.get("Content-Type", "").startswith("text/html"):
            reponse.headers.setdefault("Content-Security-Policy", CSP)
        return reponse
