# pickle-inbox-receiver

A tiny, dependency-free HTTP receiver that accepts file uploads into a local
inbox directory. It is meant to be published through
[Tailscale Funnel](https://tailscale.com/kb/1223/funnel) so a phone, a laptop,
or an assistant can drop files onto a home server without opening router ports.

## Features

- Python 3 standard library only — no `pip install`, no virtualenv.
- Listens on `127.0.0.1` plus the Tailscale interface when available, so
  tailnet clients can reach it; Funnel adds public HTTPS access.
- Bearer-token authentication on every upload, compared in constant time.
- Path traversal is rejected: files can only be written inside the inbox.
- Upload size limit of 100 MB per request (`0 < Content-Length <= 100 MB`).
- Nested target paths are created on demand (`?path=reports/2026/note.txt`).
- Health endpoint for quick checks and monitoring.
- Path matching is suffix based, so the server works both at the Funnel root
  and under a sub-path such as `/pickle-inbox`.
- Standard lifecycle scripts: `start.sh`, `stop.sh`, `status.sh`, `restart.sh`.

## Files

| File | Purpose |
| --- | --- |
| `receiver.py` | HTTP server (`GET .../health`, `POST .../upload`) |
| `start.sh` | Starts the server in the background, creates or loads the token |
| `stop.sh` | Stops the background server |
| `status.sh` | Shows process state, token location (masked), and health response |
| `restart.sh` | `stop.sh` followed by `start.sh` |
| `~/.config/pickle-inbox/.token` | Generated token (owner-only permissions) |
| `~/.config/pickle-inbox/.pid` | PID of the background server |
| `~/pickle-inbox/logs/server.log` | Runtime log |
| `~/pickle-inbox/inbox/` | Default destination directory |

Runtime data (log and inbox) lives under `~/pickle-inbox` by default; set
`PICKLE_DATA_DIR` to keep it somewhere else. The token and PID file live in
`~/.config/pickle-inbox` (override with `PICKLE_TOKEN_FILE` and
`PICKLE_PID_FILE`).

## Quick start

```bash
cd pickle-inbox-receiver
./start.sh
./status.sh
```

`start.sh` prints the listening address, the inbox directory, and the token
masked to its last four characters. On the first run, if `PICKLE_TOKEN` is not
set, a random token is generated and stored in
`~/.config/pickle-inbox/.token` with `chmod 600`.

To use a token you already have, export it before starting:

```bash
export PICKLE_TOKEN=your-token
./start.sh
```

To read the generated token:

```bash
cat ~/.config/pickle-inbox/.token
```

## Configuration

| Variable | Default | Description |
| --- | --- | --- |
| `PICKLE_TOKEN` | generated into `~/.config/pickle-inbox/.token` | Bearer token required by `POST .../upload` |
| `PICKLE_TOKEN_FILE` | `~/.config/pickle-inbox/.token` | Where the generated token is stored |
| `PICKLE_PID_FILE` | `~/.config/pickle-inbox/.pid` | Where the background server PID is stored |
| `PICKLE_DATA_DIR` | `~/pickle-inbox` | Base directory for the log and default inbox |
| `PICKLE_INBOX_DIR` | `$PICKLE_DATA_DIR/inbox` | Directory that receives the files |
| `PICKLE_BIND_HOSTS` | `127.0.0.1` + Tailscale IP | Comma-separated addresses the server listens on |
| `PORT` | `8443` | Listening port |

`start.sh`, `stop.sh`, and `status.sh` read `PORT` from the environment. If you
start on a different port, export the same value before running the other
scripts, for example `export PORT=8445`.

A home server with shared storage usually keeps the inbox on that storage:

```bash
export PICKLE_INBOX_DIR=/rosenas/data/pickle-inbox
./start.sh
```

`receiver.py` also runs directly when the token is already in the environment:

```bash
export PICKLE_TOKEN=your-token
export PICKLE_INBOX_DIR=/rosenas/data/pickle-inbox
python3 receiver.py
```

## Access over Tailscale

`start.sh` automatically adds the machine's Tailscale IPv4 address to the
listen list, so other devices in the tailnet can reach the receiver directly:

```bash
tailscale ip -4          # e.g. 100.64.12.50
curl http://100.64.12.50:8443/health
```

The server still listens on `127.0.0.1` for local checks. Set
`PICKLE_BIND_HOSTS` to override the list of addresses.

## Publish through Tailscale Funnel

If Funnel already serves other paths on this machine, add a path for the
receiver instead of replacing the root mapping. `--set-path` only adds or
updates the mapping for that one path; other Funnel paths keep working.

```bash
sudo tailscale funnel --bg --set-path=/pickle-inbox 8443
tailscale funnel status
```

The receiver is then reachable at:

```
https://<machine>.<tailnet>.ts.net/pickle-inbox/health
https://<machine>.<tailnet>.ts.net/pickle-inbox/upload
```

If nothing else uses the Funnel root, serve the receiver there instead:

```bash
sudo tailscale funnel --bg 8443
```

Both forms work without configuration changes, because the server matches
request paths by suffix (`/health`, `/upload`).

Check the public URL from another network:

```bash
curl https://<machine>.<tailnet>.ts.net/pickle-inbox/health
```

Funnel requires HTTPS on port 443, 8443, or 10000; this project uses 8443.
No router port forwarding is needed.

## Usage

Health check (no token required):

```bash
curl -s https://<machine>.<tailnet>.ts.net/pickle-inbox/health
# {"ok": true, "dir": "/rosenas/data/pickle-inbox"}
```

Upload with the file name in the query string:

```bash
curl -s -X POST \
  -H "Authorization: Bearer $PICKLE_TOKEN" \
  --data-binary @guide.html \
  "https://<machine>.<tailnet>.ts.net/pickle-inbox/upload?path=guide.html"
# {"ok": true, "saved": "/rosenas/data/pickle-inbox/guide.html", "bytes": 5120}
```

Upload with nested folders and the file name in a header:

```bash
curl -s -X POST \
  -H "Authorization: Bearer $PICKLE_TOKEN" \
  -H "X-Filename: reports/2026/notes.txt" \
  --data-binary @notes.txt \
  "https://<machine>.<tailnet>.ts.net/pickle-inbox/upload"
```

Upload without a token is rejected:

```bash
curl -s -X POST --data-binary @note.txt \
  "https://<machine>.<tailnet>.ts.net/pickle-inbox/upload?path=note.txt"
# {"ok": false, "error": "unauthorized"}
```

## Response codes

| Code | Meaning |
| --- | --- |
| `200` | File saved (`/upload`) or service healthy (`/health`) |
| `400` | Missing path, empty body, or incomplete body |
| `401` | Missing or invalid `Authorization: Bearer` header |
| `403` | Target path escapes the inbox directory |
| `404` | Unknown endpoint |
| `413` | `Content-Length` above 100 MB |

## Security notes

- Keep `PICKLE_TOKEN` secret; `~/.config/pickle-inbox/.token` is readable only
  by its owner.
- Rotate the token by stopping the server, deleting
  `~/.config/pickle-inbox/.token`, and running `./start.sh` again.
- The server listens on `127.0.0.1` and the Tailscale interface by default.
  Do not bind it to `0.0.0.0` unless you put another authenticated layer in
  front of it.
- Uploads are confined to `PICKLE_INBOX_DIR`; traversal attempts such as
  `?path=../../etc/passwd` return `403`.
