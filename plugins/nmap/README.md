# Nmap plugin

Adds aliases for common [Nmap](https://nmap.org/) scan modes. To use it, add
`nmap` to the plugins array in your zshrc file:

```zsh
plugins=(... nmap)
```

## Aliases

- `nmap_open_ports`: run `nmap --open` to show open ports.
- `nmap_list_interfaces`: run `nmap --iflist` to list local interfaces.
- `nmap_slow`: run `sudo nmap -sS -v -T1` for a slow SYN scan.
- `nmap_fin`: TCP FIN scan.
- `nmap_full`: aggressive full-port scan with OS and service detection.
- `nmap_check_for_firewall`: TCP ACK scan.
- `nmap_ping_through_firewall`: host discovery with SYN/ACK probes.
- `nmap_fast`: fast scan of common ports.
- `nmap_detect_versions`: service and OS version detection.
- `nmap_check_for_vulns`: run Nmap's vulnerability scripts.
- `nmap_full_udp`: full UDP scan.
- `nmap_traceroute`: traceroute using common ports.
- `nmap_full_with_scripts`: full scan with scripts.
- `nmap_web_safe_osscan`: OS scan limited to HTTP/HTTPS ports.
- `nmap_ping_scan`: ICMP host discovery.

## Reproducible usage example (no network scan)

This fixture demonstrates the exact arguments passed by `nmap_open_ports` without
contacting a host. It requires only Zsh and a temporary directory:

```zsh
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cat > "$tmp/nmap" <<'SH'
#!/bin/sh
printf 'nmap argv:'
printf ' <%s>' "$@"
printf '\n'
SH
chmod +x "$tmp/nmap"
PATH="$tmp:$PATH" zsh -f -c 'source ./plugins/nmap/nmap.plugin.zsh; eval "nmap_open_ports 192.0.2.10"'
test -x "$tmp/nmap" && printf 'state: stub executable present\n'
# nmap argv: <--open> <192.0.2.10>
# state: stub executable present
```

The test target `192.0.2.10` is a documentation-only address. The fixture's output
verifies the command and argument order; the stub does not perform a scan.

For a real scan, use an address or hostname you own or are explicitly authorized to
test, for example:

```zsh
nmap_open_ports 192.0.2.10
nmap_list_interfaces
nmap_slow 192.0.2.10
```

The first command expands to `nmap --open 192.0.2.10`; the second to
`nmap --iflist`; and the third to `sudo nmap -sS -v -T1 192.0.2.10`.
