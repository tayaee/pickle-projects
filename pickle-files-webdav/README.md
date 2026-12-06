# pickle-files-webdav

A WebDAV file inbox exposed over [Tailscale](https://tailscale.com/), built on
[rclone](https://rclone.org/) with an optional Google SSO layer in front using
[oauth2-proxy](https://oauth2-proxy.github.io/oauth2-proxy/).

Clients can browse, upload, edit, move, and delete files. The server root is
confined to a single inbox directory.

```
client (WebDAV / curl / browser)
   │  HTTPS (Funnel) or HTTP over the tailnet
   ▼
tailscaled  (/inbox → localhost)
   ▼
oauth2-proxy :4180        (optional; Basic htpasswd + Google SSO allowlist)
   ▼
rclone serve webdav :8443
   ▼
~/pickle-files-webdav/inbox
```

## Features

- WebDAV server via `rclone serve webdav`: `PROPFIND`, `GET`, `PUT`, `DELETE`,
  `MKCOL`, `MOVE`, `COPY`, `LOCK`/`UNLOCK`.
- Basic authentication with a multi-user `htpasswd` file (BCrypt).
- Optional Google SSO through `oauth2-proxy`, restricted by a manual email
  allowlist.
- Tailnet access over Tailscale, plus public HTTPS through Tailscale Funnel.
- Lifecycle scripts for rclone, oauth2-proxy, and Tailscale.
- No Python application server: rclone serves the files.

## Files

| File | Purpose |
| --- | --- |
| `install-rclone.sh` | Install rclone (official script, or `~/.local/bin`) |
| `start-rclone.sh` / `stop-rclone.sh` / `status-rclone.sh` / `restart-rclone.sh` | Manage the WebDAV server |
| `passwd-rclone.sh` | Add, update, delete, or list Basic-auth users |
| `install-oauth2-proxy.sh` | Install oauth2-proxy into `~/.local/bin` |
| `start-oauth2-proxy.sh` / `stop-oauth2-proxy.sh` / `status-oauth2-proxy.sh` / `restart-oauth2-proxy.sh` | Manage the SSO proxy |
| `allowed-emails.sh` | Manage the Google SSO email allowlist |
| `install-tailscale.sh` | Install Tailscale if missing |
| `start-tailscale.sh` / `stop-tailscale.sh` / `status-tailscale.sh` / `restart-tailscale.sh` | Manage the Funnel mapping |
| `runme.sh` | Restart rclone, oauth2-proxy (if configured), and Tailscale Funnel |

## Requirements

- Linux, Bash, `curl`, `tar`.
- `python3` (password hashing and status output).
- `rclone` (`./install-rclone.sh`).
- `tailscale` for tailnet/Funnel access (`./install-tailscale.sh`).
- `oauth2-proxy` only when Google SSO is wanted (`./install-oauth2-proxy.sh`).

## Quick start

```bash
cd pickle-files-webdav

./install-rclone.sh
./start-rclone.sh
./status-rclone.sh
```

On first start, if no credentials exist, an `htpasswd` file is created with the
bootstrap user `pickle` / `1`. Change it immediately:

```bash
./passwd-rclone.sh add pickle 'a-long-random-password'
./restart-rclone.sh
```

Restarting does not require credentials:

```bash
./restart-rclone.sh
```

Useful commands:

```bash
./passwd-rclone.sh add <user>   # add or update a WebDAV user
./status-rclone.sh             # health check
```

Default locations:

| Item | Path |
| --- | --- |
| Inbox (WebDAV root) | `~/pickle-files-webdav/inbox/` |
| Logs | `~/pickle-files-webdav/logs/` |
| Configuration | `~/.config/pickle-files-webdav/` |

## Configuration

All paths can be overridden with environment variables.

| Variable | Default | Description |
| --- | --- | --- |
| `PICKLE_DATA_DIR` | `~/pickle-files-webdav` | Base directory for inbox and logs |
| `PICKLE_INBOX_DIR` | `$PICKLE_DATA_DIR/inbox` | WebDAV root; nothing outside it is exposed |
| `PICKLE_PID_FILE` | `~/.config/pickle-files-webdav/.pid` | rclone PID file |
| `PICKLE_HTPASSWD_FILE` | `~/.config/pickle-files-webdav/.htpasswd` | Basic-auth user database |
| `PICKLE_ALLOWED_EMAILS_FILE` | `~/.config/pickle-files-webdav/.allowed-emails` | Google SSO allowlist |
| `PICKLE_OAUTH2_PROXY_PID_FILE` | `~/.config/pickle-files-webdav/.oauth2-proxy.pid` | oauth2-proxy PID file |
| `PORT` | `8443` | rclone listen port |
| `HOST` | `127.0.0.1` | Used to build the rclone address |
| `PICKLE_RCLONE_ADDR` | unset | Explicit rclone `--addr`, e.g. `127.0.0.1:8443` |
| `OAUTH2_PROXY_PORT` | `4180` | oauth2-proxy listen port |
| `PICKLE_FUNNEL_PATH` | `/inbox` | Public URL path used by Funnel |
| `PICKLE_RCLONE_USER` / `PICKLE_RCLONE_PASS` | unset | Single-user override (skips htpasswd) |
| `OAUTH2_PROXY_CLIENT_ID` / `OAUTH2_PROXY_CLIENT_SECRET` | unset | Google OAuth credentials |
| `OAUTH2_PROXY_COOKIE_SECRET` | generated | oauth2-proxy cookie secret |
| `OAUTH2_PROXY_REDIRECT_URL` | `https://<dns><path>/oauth2/callback` | OAuth redirect URL |

### Address binding

`start-rclone.sh` passes `--addr :8443` by default, so rclone listens on all
interfaces. Authentication is still required. To restrict it:

```bash
PICKLE_RCLONE_ADDR=127.0.0.1:8443 ./start-rclone.sh
```

When oauth2-proxy is started, it restarts rclone on `127.0.0.1:8443` so only the
proxy is reachable from outside.

## Authentication

Two methods can be active at the same time:

| Method | Used by | Stored in |
| --- | --- | --- |
| Basic auth (`htpasswd`) | scripts, agents, WebDAV clients | `~/.config/pickle-files-webdav/.htpasswd` |
| Google SSO | people in a browser | `~/.config/pickle-files-webdav/.allowed-emails` |

### Basic auth (htpasswd)

```bash
./passwd-rclone.sh list
./passwd-rclone.sh add alice 'secret'    # add or change
./passwd-rclone.sh add bob               # hidden prompt
./passwd-rclone.sh del alice
./restart-rclone.sh
```

The file contains one `user:bcrypt-hash` entry per line:

```
pickle:$2b$12$...
bob:$2b$12$...
```

Use the helper instead of editing it by hand. Legacy `.rclone-user` and
`.rclone-pass` files are still read as a fallback but are migrated to
`htpasswd` on start.

### Google SSO (oauth2-proxy)

Only emails in the allowlist are accepted. The list is manual:

```bash
./allowed-emails.sh add you@gmail.com
./allowed-emails.sh add teammate@gmail.com
./allowed-emails.sh list
./allowed-emails.sh del teammate@gmail.com
./allowed-emails.sh check you@gmail.com
```

One-time Google Cloud setup:

1. Create an OAuth 2.0 Client ID (Web application) in the Google Cloud console.
2. Add the redirect URI:
   `https://<machine>.<tailnet>.ts.net/inbox/oauth2/callback`
3. Store the credentials:

```bash
printf 'YOUR_CLIENT_ID.apps.googleusercontent.com' \
  > ~/.config/pickle-files-webdav/.google-client-id
printf 'YOUR_CLIENT_SECRET' \
  > ~/.config/pickle-files-webdav/.google-client-secret
chmod 600 ~/.config/pickle-files-webdav/.google-*
```

Start the proxy:

```bash
./start-oauth2-proxy.sh
./status-oauth2-proxy.sh
```

If Google credentials are missing, the script prints the setup steps and leaves
the Basic-auth-only rclone server running.

When oauth2-proxy is active:

- `curl -u user:password` keeps working through the htpasswd file.
- Browsers are redirected to Google and must be on the allowlist.
- Point Funnel at the proxy port, not rclone:

```bash
PORT=4180 ./start-tailscale.sh
```

## Tailscale

### Tailnet access

Any device in the same tailnet can reach the server directly:

```bash
tailscale ip -4
# e.g. 100.64.12.50

curl -u pickle:'password' http://100.64.12.50:8443/
# or with MagicDNS:
curl -u pickle:'password' http://spark2.fox-dinosaur.ts.net:8443/
```

### Public access through Funnel

```bash
./install-tailscale.sh
./start-tailscale.sh          # /inbox → 127.0.0.1:8443
tailscale funnel status
```

With oauth2-proxy:

```bash
PORT=4180 ./start-tailscale.sh
```

Funnel requires HTTPS certificates for the tailnet DNS name. If clients report
a TLS error such as `unrecognized name`, enable HTTPS in the Tailscale admin
console or provision the certificate:

```bash
sudo tailscale cert <machine>.<tailnet>.ts.net
```

Remove only this path's mapping with `./stop-tailscale.sh`.

## Usage

### curl

```bash
BASE=http://100.64.12.50:8443
AUTH='pickle:password'

curl -u "$AUTH" "$BASE/"                       # list
curl -u "$AUTH" -X PROPFIND "$BASE/"           # WebDAV properties (207)
curl -u "$AUTH" -T ./note.txt "$BASE/note.txt" # upload / overwrite (201)
curl -u "$AUTH" "$BASE/note.txt"               # download
curl -u "$AUTH" -X MKCOL "$BASE/reports/"      # create directory
curl -u "$AUTH" -X MOVE \
  -H 'Destination: /reports/note.txt' \
  "$BASE/note.txt"
curl -u "$AUTH" -X DELETE "$BASE/reports/note.txt"
```

Without credentials the server returns `401 Unauthorized`.

### rclone

```bash
rclone config create pickle webdav \
  url=http://100.64.12.50:8443/ \
  vendor=other \
  user=pickle \
  pass="$(rclone obscure 'password')"

rclone lsd pickle:
rclone copy ./file.txt pickle:folder/
rclone mount pickle: /mnt/pickle
```

### Browser

Open `https://<machine>.<tailnet>.ts.net/inbox/` for the rclone
directory listing, or the oauth2-proxy sign-in page when SSO is enabled.

## Security notes

- Keep `~/.config/pickle-files-webdav/` private (`600` for credential files).
- Use long random Basic passwords; rotate with `./passwd-rclone.sh`.
- The Google allowlist is the only authorization for SSO users. Keep it small.
- Funnel exposes the service to the public internet. Prefer tailnet-only access
  (`tailscale serve`) when public access is not needed.
- WebDAV grants write and delete access to everything under the inbox. Do not
  point `PICKLE_INBOX_DIR` at a directory containing unrelated files.
- Never commit credentials, `htpasswd`, or Google secrets.
