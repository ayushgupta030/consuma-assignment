import ipaddress, socket
from urllib.parse import urlparse
from django.conf import settings


def validate_callback_url(url):
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("callback_url must use http or https")
    if not parsed.hostname:
        raise ValueError("callback_url must contain a hostname")
    if settings.CALLBACK_ALLOW_PRIVATE:
        return
    host = parsed.hostname
    try:
        ip = ipaddress.ip_address(host)
        if not ip.is_global:
            raise ValueError("callback_url must resolve to a public IP address")
        return
    except ValueError:
        pass
    try:
        addresses = socket.getaddrinfo(
            host, parsed.port or 443, type=socket.SOCK_STREAM
        )
    except socket.gaierror as exc:
        raise ValueError("callback_url hostname could not be resolved") from exc
    for address in addresses:
        if not ipaddress.ip_address(address[4][0]).is_global:
            raise ValueError("callback_url must resolve to a public IP address")
