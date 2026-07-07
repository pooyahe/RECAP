#!/usr/bin/env python3
from __future__ import annotations

import argparse
import base64
import datetime as dt
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict


APP_ROOT = Path(__file__).resolve().parent
CERT_DIR = APP_ROOT / "certs"
CERT_PATH = CERT_DIR / "cert.pem"
KEY_PATH = CERT_DIR / "key.pem"
LOG_HTTP = APP_ROOT / "server_http.log"
LOG_HTTPS = APP_ROOT / "server_https.log"
PID_HTTP = APP_ROOT / ".server_http.pid"
PID_HTTPS = APP_ROOT / ".server_https.pid"
ENV_FILES = (APP_ROOT / ".env", APP_ROOT / "deploy" / "meetingmemo.env")


def _parse_env_file(path: Path) -> Dict[str, str]:
    parsed: Dict[str, str] = {}
    if not path.exists():
        return parsed
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            parsed[key] = value
    return parsed


def load_env() -> None:
    for path in ENV_FILES:
        for key, value in _parse_env_file(path).items():
            os.environ.setdefault(key, value)


def find_python() -> str:
    candidates = []
    if os.name == "nt":
        candidates.extend(
            [
                APP_ROOT / ".venv" / "Scripts" / "python.exe",
                APP_ROOT / "meeting_memo_realtime" / "venv" / "Scripts" / "python.exe",
            ]
        )
    else:
        candidates.extend(
            [
                APP_ROOT / ".venv" / "bin" / "python",
                APP_ROOT / "meeting_memo_realtime" / "venv" / "bin" / "python",
            ]
        )

    for candidate in candidates:
        if candidate.exists() and _python_has_uvicorn(str(candidate)):
            return str(candidate)
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    for candidate in ("python", "python3", "py"):
        resolved = _which(candidate)
        if resolved:
            return resolved
    raise RuntimeError("No Python interpreter found. Create a virtual environment and install the requirements first.")


def _which(command: str) -> str | None:
    import shutil

    return shutil.which(command)


def _python_has_uvicorn(python_executable: str) -> bool:
    check = subprocess.run(
        [python_executable, "-c", "import uvicorn"],
        cwd=str(APP_ROOT),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return check.returncode == 0


def _pid_file(https: bool) -> Path:
    return PID_HTTPS if https else PID_HTTP


def _log_file(https: bool) -> Path:
    return LOG_HTTPS if https else LOG_HTTP


def _base_url(host: str, port: int, https: bool) -> str:
    scheme = "https" if https else "http"
    display_host = "localhost" if host in {"0.0.0.0", "::"} else host
    return f"{scheme}://{display_host}:{port}"


def _is_process_running(pid: int) -> bool:
    try:
        if os.name == "nt":
            result = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}"],
                capture_output=True,
                text=True,
                check=False,
            )
            return str(pid) in result.stdout
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _read_pid(pid_path: Path) -> int | None:
    try:
        return int(pid_path.read_text(encoding="utf-8").strip())
    except (FileNotFoundError, ValueError):
        return None


def _write_pid(pid_path: Path, pid: int) -> None:
    pid_path.write_text(str(pid), encoding="utf-8")


def _remove_pid(pid_path: Path) -> None:
    if pid_path.exists():
        pid_path.unlink()


def _existing_running_pid(https: bool) -> int | None:
    pid = _read_pid(_pid_file(https))
    if pid and _is_process_running(pid):
        return pid
    _remove_pid(_pid_file(https))
    return None


def _wait_for_health(url: str, verify_tls: bool, timeout_seconds: int = 15) -> bool:
    import ssl

    context = None
    if not verify_tls:
        context = ssl._create_unverified_context()
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, context=context, timeout=2) as response:
                if response.status == 200:
                    return True
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
            time.sleep(1)
    return False


def _generate_self_signed_cert() -> None:
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.x509.oid import NameOID
    except ImportError as exc:
        raise RuntimeError(
            "HTTPS certificate generation requires the 'cryptography' package. Install dependencies with 'pip install -r meeting_memo_realtime/requirements.txt'."
        ) from exc

    CERT_DIR.mkdir(parents=True, exist_ok=True)
    hostname = socket.gethostname() or "localhost"
    addresses = {"127.0.0.1"}
    try:
        for _, _, _, _, sockaddr in socket.getaddrinfo(hostname, None):
            if sockaddr:
                addresses.add(sockaddr[0])
    except socket.gaierror:
        pass

    key = rsa.generate_private_key(public_exponent=65537, key_size=4096)
    subject = issuer = x509.Name(
        [
            x509.NameAttribute(NameOID.COUNTRY_NAME, "DE"),
            x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "Bavaria"),
            x509.NameAttribute(NameOID.LOCALITY_NAME, "Munich"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "MeetingMemo"),
            x509.NameAttribute(NameOID.COMMON_NAME, hostname),
        ]
    )

    alt_names = [x509.DNSName("localhost"), x509.DNSName(hostname)]
    for address in sorted(addresses):
        try:
            import ipaddress

            alt_names.append(x509.IPAddress(ipaddress.ip_address(address)))
        except ValueError:
            if address and address not in {"localhost", hostname}:
                alt_names.append(x509.DNSName(address))

    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=1))
        .not_valid_after(dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=365))
        .add_extension(x509.SubjectAlternativeName(alt_names), critical=False)
        .sign(key, hashes.SHA256())
    )

    KEY_PATH.write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    CERT_PATH.write_bytes(cert.public_bytes(serialization.Encoding.PEM))


def ensure_https_certs() -> None:
    if CERT_PATH.exists() and KEY_PATH.exists():
        return
    print("SSL certificates not found. Generating them...")
    _generate_self_signed_cert()


def run_server(host: str, port: int, https: bool, workers: int) -> int:
    load_env()
    if https:
        ensure_https_certs()

    python_executable = find_python()
    command = [
        python_executable,
        "-m",
        "uvicorn",
        "meeting_memo_realtime.server:app",
        "--host",
        host,
        "--port",
        str(port),
        "--workers",
        str(workers),
    ]
    if https:
        command.extend(["--ssl-keyfile", str(KEY_PATH), "--ssl-certfile", str(CERT_PATH)])
    return subprocess.run(command, cwd=str(APP_ROOT), env=os.environ.copy(), check=False).returncode


def start_server(host: str, port: int, https: bool, workers: int) -> int:
    load_env()
    existing_pid = _existing_running_pid(https)
    if existing_pid:
        print(f"Server is already running with PID {existing_pid}.")
        return 1

    if https:
        ensure_https_certs()

    python_executable = find_python()
    log_path = _log_file(https)
    pid_path = _pid_file(https)
    command = [
        python_executable,
        "-m",
        "uvicorn",
        "meeting_memo_realtime.server:app",
        "--host",
        host,
        "--port",
        str(port),
        "--workers",
        str(workers),
    ]
    if https:
        command.extend(["--ssl-keyfile", str(KEY_PATH), "--ssl-certfile", str(CERT_PATH)])

    log_handle = log_path.open("ab")
    kwargs = {
        "cwd": str(APP_ROOT),
        "stdout": log_handle,
        "stderr": subprocess.STDOUT,
        "stdin": subprocess.DEVNULL,
        "close_fds": True,
        "env": os.environ.copy(),
    }
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
    else:
        kwargs["start_new_session"] = True

    process = subprocess.Popen(command, **kwargs)
    _write_pid(pid_path, process.pid)

    health_ok = _wait_for_health(
        f"{_base_url(host, port, https)}/api/health",
        verify_tls=not https,
    )
    if not health_ok:
        print(f"Server failed to start. Check {log_path.name} for details.")
        return 1

    protocol = "HTTPS" if https else "HTTP"
    print(f"{protocol} server started successfully.")
    print(f"  Web UI: {_base_url(host, port, https)}/")
    if _coerce_bool_env("RECAP_ENABLE_DOCS", False):
        print(f"  API docs: {_base_url(host, port, https)}/docs")
    print(f"  Logs: {log_path.name}")
    print(f"  Stop with: {Path(__file__).name} stop{' --https' if https else ''}")
    if https:
        print("  Note: browsers will warn about the self-signed certificate.")
    return 0


def stop_server(https: bool) -> int:
    pid_path = _pid_file(https)
    pid = _read_pid(pid_path)
    if not pid:
        print("No server PID file found.")
        return 1
    if not _is_process_running(pid):
        _remove_pid(pid_path)
        print("Server is not running.")
        return 1

    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            os.kill(pid, signal.SIGTERM)
            deadline = time.time() + 10
            while time.time() < deadline and _is_process_running(pid):
                time.sleep(0.2)
            if _is_process_running(pid):
                os.kill(pid, signal.SIGKILL)
    except Exception as exc:
        print(f"Failed to stop server with PID {pid}: {exc}")
        return 1

    _remove_pid(pid_path)
    print(f"Server with PID {pid} stopped.")
    return 0


def status_server(https: bool, host: str, port: int) -> int:
    pid = _existing_running_pid(https)
    url = f"{_base_url(host, port, https)}/api/health"
    healthy = _wait_for_health(url, verify_tls=not https, timeout_seconds=2)
    if pid:
        print(f"Server PID: {pid}")
    else:
        print("Server PID: not running")
    print(f"Health URL: {url}")
    print(f"Healthy: {'yes' if healthy else 'no'}")
    return 0 if pid and healthy else 1


def generate_certificates() -> int:
    load_env()
    ensure_https_certs()
    print(f"Certificate: {CERT_PATH}")
    print(f"Key: {KEY_PATH}")
    return 0


def _coerce_bool_env(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() not in {"0", "false", "no", "off"}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Cross-platform RECAP server control")
    subparsers = parser.add_subparsers(dest="command", required=True)

    def add_common_flags(subparser: argparse.ArgumentParser, include_workers: bool = False) -> None:
        subparser.add_argument("--host", default=os.getenv("RECAP_HOST", "0.0.0.0"))
        subparser.add_argument("--port", type=int, default=int(os.getenv("RECAP_HTTPS_PORT", "8443")))
        subparser.add_argument("--https", action="store_true", default=True)
        subparser.add_argument("--http", dest="https", action="store_false")
        if include_workers:
            subparser.add_argument("--workers", type=int, default=int(os.getenv("RECAP_WORKERS", "1")))

    start = subparsers.add_parser("start", help="Start the server in the background")
    add_common_flags(start, include_workers=True)

    run = subparsers.add_parser("run", help="Run the server in the foreground")
    add_common_flags(run, include_workers=True)

    stop = subparsers.add_parser("stop", help="Stop the background server")
    add_common_flags(stop)

    status = subparsers.add_parser("status", help="Show server status")
    add_common_flags(status)

    certs = subparsers.add_parser("generate-certs", help="Generate self-signed HTTPS certificates")
    certs.add_argument("--https", action="store_true", default=True)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    load_env()

    if args.command in {"stop", "status"} and "RECAP_HTTPS_PORT" not in os.environ and not args.https:
        args.port = int(os.getenv("RECAP_HTTP_PORT", "8000"))

    if args.command == "start":
        if not args.https and args.port == 8443:
            args.port = int(os.getenv("RECAP_HTTP_PORT", "8000"))
        return start_server(args.host, args.port, args.https, args.workers)
    if args.command == "run":
        if not args.https and args.port == 8443:
            args.port = int(os.getenv("RECAP_HTTP_PORT", "8000"))
        return run_server(args.host, args.port, args.https, args.workers)
    if args.command == "stop":
        return stop_server(args.https)
    if args.command == "status":
        return status_server(args.https, args.host, args.port)
    if args.command == "generate-certs":
        return generate_certificates()
    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
