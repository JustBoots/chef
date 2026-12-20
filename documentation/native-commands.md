# Native Chef terminal commands

These commands are implemented in Chef's core Python runtime, not as Python plugins or external utilities. They work on Windows and Unix-like systems where the underlying operating-system capability exists.

## Files and directories

| Command | Usage | Purpose |
|---|---|---|
| `cp` | `cp <source> <destination>` | Copy a file or directory. |
| `mv` | `mv <source> <destination>` | Move or rename a path. |
| `rmdir` | `rmdir <directory>` | Remove an empty directory. |
| `ln` | `ln <target> <link> --symbolic` | Create a symbolic link; without the flag, copy the target. |
| `readlink` | `readlink <path>` | Read a symbolic link. |
| `realpath` | `realpath <path>` | Resolve a path to its absolute form. |
| `basename` / `dirname` | `basename <path>` | Extract path components. |
| `file` | `file <path>` | Identify a path and basic text/binary type. |
| `stat` | `stat <path>` | Show size, type, timestamps and mode. |
| `du` / `df` | `du [path]`, `df [path]` | Estimate path size and report filesystem capacity. |
| `findfiles` | `findfiles <glob> [directory]` | Recursively find matching filenames. |

## Text and data

| Command | Usage | Purpose |
|---|---|---|
| `grep` | `grep <regex> <file>...` | Search text files with a regular expression. |
| `head` / `tail` | `head <file> [lines]` | Display the first or last lines. |
| `wc` | `wc <file>...` | Count lines, words and characters. |
| `sort` / `uniq` | `sort <file>` | Sort lines or remove adjacent duplicates. |
| `cut` | `cut <delimiter> <field> <file>` | Extract a 1-based delimited field. |
| `tr` | `tr <characters> <replacement> <file>` | Translate characters. |
| `json` | `json <file>` | Parse and pretty-print JSON. |
| `diff` | `diff <file-a> <file-b>` | Show a unified text diff. |
| `calc` | `calc <a> <operator> <b>` | Calculate using +, -, *, /, %, or **. |

## System and networking

- `env`, `printenv`: inspect environment variables.
- `whoami`, `hostname`, `uname`, `date`, `uptime`: inspect basic host and time information.
- `ps`: list processes; `kill <pid> [--force]`: signal/terminate a process.
- `where <executable>`, `whichall <command>`: locate an executable.
- `ipconfig`, `netinfo`, `ports`: inspect local interface, host and listening-port information.
- `dns <hostname>`: resolve a hostname.
- `portcheck <host> <port> [timeout]`: test TCP reachability to one host and port.
- `tlsinfo <hostname> [port]`: inspect a server's verified TLS certificate and negotiated protocol.
- `httphead <http(s)-url>`: issue a HEAD request and show response headers.

## Security and forensics utilities

- `hash <file> [algorithm]`: calculate a file digest (SHA-256 by default).
- `verifyhash <file> <expected-sha256>`: compare a file against a known SHA-256 digest.
- `strings <file> [minimum-length]`: extract printable ASCII strings.
- `hexdump <file> [bytes]`: inspect a bounded prefix of a file in hexadecimal.
- `base64 encode <text-or-file>` / `base64 decode <value>`: encode or decode Base64.
- `urlencode <value>` / `urldecode <value>`: encode or decode URL components.
- `uuid`: generate a random UUID.

These are intended for administration, learning, troubleshooting and defensive analysis of systems you own or are authorised to assess. Network checks are limited to the explicitly supplied host/port; Chef does not perform port-range scans, exploitation, credential attacks or stealth operations.

## Notes

- Paths are resolved relative to Chef's current working directory.
- Network operations use bounded timeouts where applicable.
- Commands that terminate processes or modify files should be used carefully.
- A platform may not provide every underlying utility (for example, `ss` on minimal Linux installations); Chef reports the available command's output rather than silently installing dependencies.
