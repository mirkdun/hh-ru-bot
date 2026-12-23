#!/usr/bin/env python3
"""Local CONNECT proxy that binds outbound IPv4 sockets to a chosen macOS interface."""
import asyncio
import re
import socket
import sys
import time
from urllib.parse import urlsplit

IP_BOUND_IF = 25
IFACE = "en0"
HOST = "127.0.0.1"
PORT = 29230
DNS_SERVER = "192.168.1.1"
DNS_CACHE_TTL = 300

_dns_cache = {}

try:
    IFINDEX = socket.if_nametoindex(IFACE)
except OSError as e:
    print(f"interface {IFACE} not found: {e}", file=sys.stderr)
    raise SystemExit(2)


def make_bound_socket():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.IPPROTO_IP, IP_BOUND_IF, IFINDEX)
    sock.setblocking(False)
    return sock


async def resolve_direct(host):
    """Resolve A records through the LAN resolver, bypassing VPN DNS rewrite."""
    now = time.time()
    cached = _dns_cache.get(host)
    if cached and cached[0] > now:
        return cached[1]
    ips = []
    try:
        proc = await asyncio.create_subprocess_exec(
            "dig", f"@{DNS_SERVER}", host, "A", "+short", "+time=2", "+tries=1",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        out, _ = await asyncio.wait_for(proc.communicate(), timeout=4)
        for line in out.decode("ascii", "ignore").splitlines():
            line = line.strip().rstrip(".")
            if re.fullmatch(r"(?:\d{1,3}\.){3}\d{1,3}", line):
                ips.append(line)
    except (OSError, asyncio.TimeoutError):
        pass
    ips = list(dict.fromkeys(ips))
    if ips:
        _dns_cache[host] = (now + DNS_CACHE_TTL, ips)
    return ips


async def connect_bound(host, port):
    loop = asyncio.get_running_loop()
    addresses = [(ip, port) for ip in await resolve_direct(host)]
    if not addresses:
        infos = await loop.getaddrinfo(host, port, family=socket.AF_INET, type=socket.SOCK_STREAM)
        addresses = [info[4] for info in infos]
    last_error = None
    for address in addresses:
        sock = make_bound_socket()
        try:
            await loop.sock_connect(sock, address)
            return sock
        except OSError as e:
            last_error = e
            sock.close()
    raise last_error or OSError(f"no IPv4 address for {host}")


async def pipe(reader, writer):
    try:
        while True:
            data = await reader.read(65536)
            if not data:
                break
            writer.write(data)
            await writer.drain()
    except (ConnectionError, asyncio.IncompleteReadError, BrokenPipeError):
        pass
    finally:
        try:
            if writer.can_write_eof():
                writer.write_eof()
        except OSError:
            pass


async def open_stream(host, port):
    sock = await connect_bound(host, port)
    return await asyncio.open_connection(sock=sock)


async def tunnel_client(reader, writer, host, port):
    try:
        remote_reader, remote_writer = await open_stream(host, port)
    except OSError:
        writer.write(b"HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\n\r\n")
        await writer.drain()
        writer.close()
        return
    writer.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
    await writer.drain()
    await tunnel(reader, writer, remote_reader, remote_writer)


async def tunnel(reader, writer, remote_reader, remote_writer):
    tasks = [
        asyncio.create_task(pipe(reader, remote_writer)),
        asyncio.create_task(pipe(remote_reader, writer)),
    ]
    done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    for task in pending:
        task.cancel()
    await asyncio.gather(*pending, return_exceptions=True)
    for stream in (writer, remote_writer):
        try:
            stream.close()
        except OSError:
            pass


def parse_host_port(value, default_port):
    if value.startswith("["):
        host, _, rest = value[1:].partition("]")
        if rest.startswith(":"):
            return host, int(rest[1:])
        return host, default_port
    if ":" in value:
        host, port = value.rsplit(":", 1)
        return host, int(port)
    return value, default_port


async def forward_http(reader, writer, method, target, version, header):
    parsed = urlsplit(target)
    if not parsed.hostname:
        writer.write(b"HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n")
        await writer.drain()
        writer.close()
        return
    port = parsed.port or 80
    try:
        remote_reader, remote_writer = await open_stream(parsed.hostname, port)
    except OSError:
        writer.write(b"HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\n\r\n")
        await writer.drain()
        writer.close()
        return
    path = parsed.path or "/"
    if parsed.query:
        path += "?" + parsed.query
    lines = header.split(b"\r\n")
    lines[0] = f"{method} {path} {version}".encode("latin1")
    remote_writer.write(b"\r\n".join(lines) + b"\r\n")
    await remote_writer.drain()
    await tunnel(reader, writer, remote_reader, remote_writer)


async def handle(reader, writer):
    try:
        header = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=15)
        first = header.split(b"\r\n", 1)[0].decode("latin1")
        parts = first.split()
        if len(parts) != 3:
            raise ValueError("bad request line")
        method, target, version = parts
        if method.upper() == "CONNECT":
            host, port = parse_host_port(target, 443)
            await tunnel_client(reader, writer, host, port)
        else:
            await forward_http(reader, writer, method, target, version, header)
    except (asyncio.IncompleteReadError, asyncio.TimeoutError, ValueError, UnicodeError):
        try:
            writer.close()
        except OSError:
            pass


async def main():
    server = await asyncio.start_server(handle, HOST, PORT)
    print(f"ready {HOST}:{PORT} iface={IFACE} index={IFINDEX}", flush=True)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
