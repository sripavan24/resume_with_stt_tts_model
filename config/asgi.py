import os


def _patch_zope_interface() -> None:
    try:
        import zope.interface.interface
        InterfaceClass = zope.interface.interface.InterfaceClass

        def _or(self, other):
            return self

        InterfaceClass.__or__ = _or
    except ImportError:
        pass


_patch_zope_interface()

from django.core.asgi import get_asgi_application  # noqa: E402

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

django_asgi_app = get_asgi_application()

from channels.routing import ProtocolTypeRouter, URLRouter  # noqa: E402
from channels.auth import AuthMiddlewareStack  # noqa: E402

from config.routing import websocket_urlpatterns  # noqa: E402

application = ProtocolTypeRouter(
    {
        "http": django_asgi_app,
        "websocket": AuthMiddlewareStack(
            URLRouter(websocket_urlpatterns)
        ),
    }
)
