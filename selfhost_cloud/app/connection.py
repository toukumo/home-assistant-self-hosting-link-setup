"""Read the public connection file (ha-connection.json) made by the server.

The file holds only public material: the server URL, its public token key
and its CA certificate. Anything else is refused.
"""

from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
import ipaddress
import json
import re
from urllib.parse import urlsplit

from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import load_pem_public_key

FILES = ("ca.pem", "jwt-public.pem", "selfhost.json", "configuration-fragment.yaml")
SERVER_FIELDS = ("api_server", "relayer_server", "account_link_server", "remotestate_server", "acme_server")
LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
HOST = re.compile(rf"(?:{LABEL}\.)+[a-z]{{2,63}}(?:/[A-Za-z0-9._~-]+)*")
MAX_FILE = 8192
PROBE_LOOPBACK = False  # tests only: loopback in the app is not Home Assistant's host


VOICE_KEYS = (frozenset({"stt", "tts"}), frozenset({"stt", "tts", "tts_ja"}))
VOICE_URI = re.compile(r"tcp://(?:\[[0-9a-fA-F:]+\]|[0-9.]+):[0-9]{1,5}")
LOCAL_NETWORKS = tuple(ipaddress.ip_network(net) for net in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8", "fc00::/7", "::1/128"))
# Basic voice: the official Whisper and Piper apps by their Supervisor host names
# (same as the shim's selfhost_voice.MANAGED). A name must resolve into the hassio network.
MANAGED_VOICE = {"stt": "tcp://core-whisper:10300", "tts": "tcp://core-piper:10200"}
MANAGED_URIS = frozenset(MANAGED_VOICE.values())
HASSIO_NETWORK = ipaddress.ip_network("172.30.32.0/23")


@dataclass(frozen=True)
class Connection:
    url: str
    host: str
    ca: bytes
    jwt_public: bytes
    # Local Wyoming services for Cloud voice, as sorted (name, tcp://IP:port) pairs.
    voice: tuple = ()

    def settings(self) -> bytes:
        """selfhost/cloud.json read by the shim."""
        data = {"url": self.url, "jwt_public": "jwt-public.pem", "ca": "ca.pem"}
        if self.voice:
            data["local_voice"] = dict(self.voice)
        return (json.dumps(data, indent=2) + "\n").encode()

    def fragment(self) -> str:
        """The cloud: block appended to configuration.yaml."""
        return "cloud:\n  mode: development\n" + "".join(
            f"  {field}: {self.host}\n" for field in SERVER_FIELDS
        )


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate field")
        result[key] = value
    return result


def parse(data: bytes) -> Connection:
    """Validate a connection file; raise ValueError with a plain reason."""
    try:
        bundle = json.loads(data, object_pairs_hook=_unique)
    except (UnicodeError, RecursionError, json.JSONDecodeError):
        raise ValueError("not_json") from None
    if (not isinstance(bundle, dict) or set(bundle) != {"schema", "files"} or bundle["schema"] != 1
            or not isinstance(bundle["files"], dict) or set(bundle["files"]) != set(FILES)):
        raise ValueError("not_connection_file")
    files = {}
    for name, value in bundle["files"].items():
        if not isinstance(value, str) or len(value) > 12000:
            raise ValueError("not_connection_file")
        try:
            files[name] = base64.b64decode(value, validate=True)
        except (ValueError, binascii.Error):
            raise ValueError("not_connection_file") from None
        if len(files[name]) > MAX_FILE:
            raise ValueError("not_connection_file")
    try:
        info = json.loads(files["selfhost.json"], object_pairs_hook=_unique)
    except (UnicodeError, json.JSONDecodeError):
        raise ValueError("not_connection_file") from None
    connection = validate(info.get("url") if isinstance(info, dict) else None,
                          files["ca.pem"], files["jwt-public.pem"])
    # The server writes the same block; a different one means a hand-edited file.
    if files["configuration-fragment.yaml"].decode("utf-8", "replace") != connection.fragment():
        raise ValueError("fragment_mismatch")
    return connection


def validate(url, ca_pem: bytes, jwt_pem: bytes) -> Connection:
    """Check the server address and public keys; raise ValueError(reason)."""
    if not isinstance(url, str) or not url.startswith("https://") or not HOST.fullmatch(url[8:]):
        raise ValueError("bad_server_address")
    host = url[8:]
    if host.split("/")[0].rsplit(".", 1)[-1] in {"test", "local", "localhost", "invalid", "example"}:
        raise ValueError("bad_server_address")
    try:
        ca = x509.load_pem_x509_certificate(ca_pem)
        is_ca = ca.extensions.get_extension_for_class(x509.BasicConstraints).value.ca
        key = load_pem_public_key(jwt_pem)
    except (ValueError, x509.ExtensionNotFound):
        raise ValueError("bad_keys") from None
    if not is_ca or not isinstance(key, rsa.RSAPublicKey) or key.key_size < 2048:
        raise ValueError("bad_keys")
    return Connection(url, host, ca_pem, jwt_pem)


def on_hassio_network(address) -> bool:
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    return ip.version == 4 and ip in HASSIO_NETWORK


def voice_address(uri: str) -> tuple[str, int]:
    """(IP, port) to connect to; a Basic voice name must resolve into the hassio network only.

    IPv4 only: the hassio network may be dual-stack (fd0c:ac1e:2100::/48) and Docker's DNS then
    answers with IPv6 too; only the IPv4 side is checked and used.
    """
    import socket  # noqa: PLC0415

    parts = urlsplit(uri)
    if uri not in MANAGED_URIS:
        return parts.hostname, parts.port
    infos = socket.getaddrinfo(parts.hostname, parts.port, family=socket.AF_INET, type=socket.SOCK_STREAM)
    addresses = sorted({str(info[4][0]) for info in infos})
    if not addresses or not all(on_hassio_network(address) for address in addresses):
        raise OSError("voice service name resolves outside the Supervisor network")
    return addresses[0], parts.port


def _read_info(sock, limit: int):
    """The data of a Wyoming info answer; None when it is larger than limit; ValueError if not info."""
    stream = sock.makefile("rb")
    line = stream.readline(1024 * 1024 + 1)
    header = json.loads(line or b"null")
    if not isinstance(header, dict) or header.get("type") != "info":
        raise ValueError("not a Wyoming info answer")
    data = header.get("data") if isinstance(header.get("data"), dict) else {}
    length = header.get("data_length") or 0
    if type(length) is not int or length < 0:
        raise ValueError("bad data length")
    if length > limit:
        return None
    if length:
        extra = json.loads(stream.read(length))
        if isinstance(extra, dict):
            data = {**data, **extra}
    return data


def describe(uri: str, timeout: float = 5.0, limit: int = 4 * 1024 * 1024) -> dict:
    """A Wyoming service's info data; OSError when unreachable, ValueError when it is not Wyoming."""
    import socket  # noqa: PLC0415

    local_voice({"stt": uri, "tts": uri})  # same address rules; raises ValueError
    with socket.create_connection(voice_address(uri), timeout=timeout) as sock:
        sock.settimeout(timeout)
        sock.sendall(b'{"type": "describe"}\n')
        try:
            data = _read_info(sock, limit)
        except (UnicodeError, RecursionError):
            raise ValueError("not a Wyoming info answer") from None
    if data is None:
        raise ValueError("info answer too large")
    return data


def probe_voice(uri: str, kind: str, timeout: float = 3.0) -> str:
    """Ask a Wyoming service to describe itself: ok, wrong_service or unreachable.

    Proves reachability and the advertised capability only; no audio is sent.
    """
    import socket  # noqa: PLC0415

    local_voice({"stt": uri, "tts": uri})  # same address rules; raises ValueError
    parts = urlsplit(uri)
    if uri not in MANAGED_URIS and ipaddress.ip_address(parts.hostname).is_loopback and not PROBE_LOOPBACK:
        # Loopback means Home Assistant's own host; this app has its own network.
        return "cannot_check_loopback"
    try:
        with socket.create_connection(voice_address(uri), timeout=timeout) as sock:
            sock.settimeout(timeout)
            sock.sendall(b'{"type": "describe"}\n')
            data = _read_info(sock, 1024 * 1024)
            if data is None:
                return "ok"  # A Wyoming service; its catalogue is just too large to read here.
    except OSError:
        return "unreachable"
    except (ValueError, UnicodeError, RecursionError):
        return "wrong_service"
    programs = data.get("asr" if kind == "stt" else "tts")
    return "ok" if isinstance(programs, list) and programs else "wrong_service"


def local_voice(config) -> tuple:
    """Check a local_voice block (same rules as the shim); raise ValueError."""
    if not isinstance(config, dict) or frozenset(config) not in VOICE_KEYS:
        raise ValueError("bad_voice")
    for value in config.values():
        if isinstance(value, str) and value in MANAGED_URIS:
            continue  # exactly one of the two Basic voice names
        if not isinstance(value, str) or len(value) > 128 or not VOICE_URI.fullmatch(value):
            raise ValueError("bad_voice")
        try:
            uri = urlsplit(value)
            address = ipaddress.ip_address(uri.hostname or "")
            port = uri.port
        except ValueError:
            raise ValueError("bad_voice") from None
        if not port:
            raise ValueError("bad_voice")
        if not any(address in net for net in LOCAL_NETWORKS if net.version == address.version):
            raise ValueError("bad_voice")
    return tuple(sorted(config.items()))
