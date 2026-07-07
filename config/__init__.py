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
