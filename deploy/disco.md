# Deploying a personal Mataroa blog with Disco and R2

## Disco project

Create a new project without a linked GitHub repository. GitHub Actions submits
the deployment directory only after uploading and checking the static files.

```sh
disco projects:add --name mataroa-seokjun
disco postgres:create --project mataroa-seokjun --env-var DATABASE_URL
disco env:set --project mataroa-seokjun \
  DOMAIN=manage-blog.seokjun.kim SIGNUPS_ENABLED=0 TRUST_PROXY_HTTPS=1 \
  "SECRET_KEY=$(openssl rand -hex 48)"
```

Use a dedicated database and keep the generated `SECRET_KEY` stable across
deployments. `TRUST_PROXY_HTTPS=1` relies on Disco's reverse proxy setting
`X-Forwarded-Proto`; keep Gunicorn accessible only through that proxy.

If the PostgreSQL add-on is unavailable, create a separate internal-only Disco
project named `mataroa-seokjun-db` from [`disco-postgres`](disco-postgres).
Set `POSTGRES_USER=mataroa`, `POSTGRES_DB=mataroa`, and `POSTGRES_PASSWORD`
before deploying that directory. Set the app project's `DATABASE_URL` to
`postgres://mataroa:<password>@mataroa-seokjun-db-db:5432/mataroa`. Back up the
database separately; keep the database project and its volume when redeploying
the app.

For staging, use the temporary hostname returned by `projects:add` as `DOMAIN`.
Register the corresponding `USERNAME.DOMAIN` explicitly when testing the author
view. For production, register `manage-blog.seokjun.kim` and
`USERNAME.manage-blog.seokjun.kim` in DNS and on the Disco project.

## R2 and GitHub Actions

Create a dedicated R2 bucket, connect `static.seokjun.kim` as its public custom
domain, and issue an R2 Object Read & Write key scoped to that bucket.

Set these GitHub Actions **repository variables**:

| Variable | Value |
| --- | --- |
| `DISCO_PROJECT` | `mataroa-seokjun` |
| `R2_BUCKET` | The static bucket name |
| `R2_ENDPOINT` | The bucket's S3 API endpoint, e.g. `https://<account-id>.r2.cloudflarestorage.com` |
| `STATIC_ORIGIN` | `https://static.seokjun.kim` |

In the GitHub Actions environment named `disco`, set these **secrets**:

| Secret | Value |
| --- | --- |
| `R2_ACCESS_KEY_ID` | R2 S3 access key ID |
| `R2_SECRET_ACCESS_KEY` | R2 S3 secret access key |
| `DISCO_CONFIG` | Disco CLI config JSON containing a dedicated CI key |

Create the CI key with `disco invite:create mataroa-ci`. Accept the CLI invite
with `DISCO_CONFIG_PATH` pointed at a fresh, private config path, then use that
file as the secret. Keep access to the GitHub environment restricted to `main`.

The **Check** workflow runs on pushes to `main` and can also be dispatched
manually. It runs `collectstatic`, uploads the assets to an immutable release
prefix, and sends the checked-out revision and its manifest to Disco. Disco
runs `migrate --noinput` against PostgreSQL before routing traffic to Gunicorn.
Keep static releases available for as long as their deployments can be rolled
back. Rollback of application code does not undo database migrations.

## First login and DNS cutover

Create the owner account once the first deployment is live:

```sh
disco run --project mataroa-seokjun "/app/.venv/bin/python manage.py createsuperuser"
```

Use the Mataroa dashboard to set the owner's custom domain. Test the post list,
an individual post, RSS, login, publishing, and the Django admin's R2 assets
on staging. Once ready, point `blog.seokjun.kim` to the Disco server, add it to
the project, and set it as the owner's final custom domain. The original
site's posts and images are not imported by this setup.
