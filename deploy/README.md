# Deploy

The backend runs as one Docker container on the Hetzner server, listening only on
`127.0.0.1:8020`. The server's web server (nginx) handles HTTPS and forwards to it.

## Files

| File | What it is |
|---|---|
| `Dockerfile` | The image: Python 3.12 slim, runtime dependencies only, runs as a non-root user. |
| `compose.yaml` | How the container runs: read-only filesystem, no extra privileges, 1 GB memory cap, log rotation, healthcheck, restart on failure. |
| `lock.sh` | Rebuilds `backend/requirements.lock` (exact versions + sha256 hashes) from `backend/pyproject.toml`, using pip only. |
| `env.example` | The settings to copy into `deploy/.env` (git-ignored). |
| `nginx-site.conf.example` | Web server template for the go-live step; needs the chosen address and certificate. |

The image is built from `backend/` only, so nothing in `private/` and no `.env` file can end up inside it.

## First start on the server

```sh
git clone https://github.com/sabihusman/shuaib-collection.git /opt/shuaib-collection
cd /opt/shuaib-collection
cp deploy/env.example deploy/.env && chmod 600 deploy/.env
# edit deploy/.env: fill UPLOAD_TOKEN, ADMIN_PASSWORD, GEMINI_API_KEY
install -d -m 750 -o 10001 -g 10001 /srv/shuaib   # the container's user owns its data folder
docker compose -f deploy/compose.yaml up -d --build
docker compose -f deploy/compose.yaml ps            # should say "healthy" after a minute
```

## Update

```sh
cd /opt/shuaib-collection && git pull
docker compose -f deploy/compose.yaml up -d --build
```

Uploads live in `/srv/shuaib` on the host and survive rebuilds. Originals are read-only files there:
never delete or edit them.

## Changing dependencies

Edit `backend/pyproject.toml`, then run `sh deploy/lock.sh` from the repo root and commit both files.
The image installs only what the lock lists, checked by hash; the build stops if a dependency in
`pyproject.toml` is missing from the lock.

## Check

```sh
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8020/review   # 401 = running
docker compose -f deploy/compose.yaml logs --tail 50
```
