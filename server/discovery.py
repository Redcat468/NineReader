"""Annonce du serveur sur le réseau local (mDNS / DNS-SD) : l'app Android le trouve toute seule."""
from __future__ import annotations

import logging
import socket

from .config import CFG

log = logging.getLogger("ninereader")
TYPE = "_ninereader._tcp.local."
_zc = None
_info = None


def nom_machine() -> str:
    return f"NineReader sur {socket.gethostname()}"


def _adresses() -> list[bytes]:
    ips = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    try:  # adresse de la route par défaut (la plus fiable sur le LAN)
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("192.168.0.1", 9))
        ips.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    return [socket.inet_aton(ip) for ip in ips if not ip.startswith("127.")]


def publier() -> None:
    global _zc, _info
    try:
        from zeroconf import ServiceInfo, Zeroconf
        port = CFG.get("web", {}).get("port", 8420)
        nom = (CFG.get("nom") or nom_machine()).replace(".", " ")
        _info = ServiceInfo(TYPE, f"{nom}.{TYPE}", addresses=_adresses(), port=port,
                            properties={"api": "1", "name": nom}, server=f"{socket.gethostname()}.local.")
        _zc = Zeroconf()
        _zc.register_service(_info, allow_name_change=True)
        log.info("annoncé sur le réseau : %s port %s", nom, port)
    except Exception:
        log.exception("annonce mDNS impossible (l'app pourra toujours se connecter par adresse IP)")


def retirer() -> None:
    try:
        if _zc and _info:
            _zc.unregister_service(_info)
            _zc.close()
    except Exception:
        pass
