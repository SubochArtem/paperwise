import ipaddress

LOCAL_HOST_SUFFIXES = (".localhost", ".local", ".internal")


def is_public_ip(address: str) -> bool:
    ip = ipaddress.ip_address(address.split("%", 1)[0])
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast


def is_private_host(host: str) -> bool:
    """True for hosts that are internal on sight: private IP literals and local names.

    Public-looking names can still resolve to private addresses; the HTTP client checks those.
    """
    name = host.strip("[]").rstrip(".").lower()
    try:
        return not is_public_ip(name)
    except ValueError:
        return name == "localhost" or name.endswith(LOCAL_HOST_SUFFIXES) or "." not in name
