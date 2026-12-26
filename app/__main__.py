"""Arranque: python -m app  (muestra las direcciones para el iPad)."""
import argparse
import socket
import subprocess
import sys

import uvicorn

from app.main import create_app


def _run(*command: str) -> str:
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=3).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def local_addresses() -> list:
    """Direcciones de la red local, sin necesitar Internet."""
    found = []
    if sys.platform == "darwin":
        found = [_run("ipconfig", "getifaddr", f"en{n}") for n in range(6)]
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("10.255.255.255", 1))  # no envía datos; solo elige la interfaz
        found.append(probe.getsockname()[0])
    except OSError:
        pass
    finally:
        probe.close()
    return list(dict.fromkeys(a for a in found if a and not a.startswith("127.")))


def bonjour_name() -> str:
    name = _run("scutil", "--get", "LocalHostName") if sys.platform == "darwin" else ""
    return f"{name}.local" if name else ""


def main() -> None:
    parser = argparse.ArgumentParser(description="Servidor de Entre Viches")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="0.0.0.0")
    args = parser.parse_args()

    check = socket.socket()
    check.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        check.bind((args.host, args.port))
    except OSError:
        sys.exit(f"El puerto {args.port} está ocupado. ¿Ya hay un servidor abierto? Usa --port para cambiarlo.")
    finally:
        check.close()

    hosts = local_addresses()
    if bonjour_name():
        hosts.append(bonjour_name())
    print("\n=== Entre Viches ===")
    if not hosts:
        print("No se detectó la red local. Conecta el Mac al Wi-Fi y vuelve a arrancar.")
    for host in hosts:
        print(f"  iPad (invitados):  http://{host}:{args.port}/menu")
        print(f"  Barra:             http://{host}:{args.port}/barra")
    print(f"  En este Mac:       http://localhost:{args.port}/barra")
    print("Deja esta ventana abierta. Para detener: Ctrl+C\n")
    uvicorn.run(create_app(), host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
