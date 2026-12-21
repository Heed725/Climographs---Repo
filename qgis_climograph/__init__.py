"""QGIS entry point for Climograph Layout."""


def classFactory(iface):
    from .plugin import ClimographPlugin

    return ClimographPlugin(iface)
