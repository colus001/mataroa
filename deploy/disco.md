# Deploying a personal Mataroa blog with Disco and R2

## Disco project

Create a Disco project linked to the GitHub repository. Disco builds the image
and runs the deployment when the configured branch changes.

```sh
disco projects:add --name mataroa-seokjun --github colus001/mataroa --branch main
disco env:set --project mataroa-seokjun \
  DOMAIN=mataroa.seokjun.kim SIGNUPS_ENABLED=0 TRUST_PROXY_HTTPS=1 \
  MANAGE_BLOG_ON_CANONICAL_HOST=1 \
  "SECRET_KEY=$(openssl rand -hex 48)"
```

Use a separate database and login on the existing PostgreSQL instance. Set
`DATABASE_URL` in Disco and back up that database separately. Keep the
`SECRET_KEY` stable across deployments. `TRUST_PROXY_HTTPS=1` relies on Disco's
reverse proxy setting `X-Forwarded-Proto`; keep Gunicorn accessible only through
that proxy.

For staging, use the temporary hostname returned by `projects:add` as `DOMAIN`.
For production, register `mataroa.seokjun.kim` in DNS and on the Disco project
before switching `DOMAIN`. With `MANAGE_BLOG_ON_CANONICAL_HOST=1`, writers create
and edit posts and pages on the management hostname; each public blog uses its
account's custom domain.

## R2

Connect `static.seokjun.kim` as the public custom domain of
`mataroa-seokjun-static`. Issue an R2 Object Read & Write key scoped to that
bucket. Set the following **Disco project environment variables**:

| Variable | Value |
| --- | --- |
| `R2_BUCKET` | `mataroa-seokjun-static` |
| `R2_ENDPOINT` | The bucket's S3 API endpoint, e.g. `https://<account-id>.r2.cloudflarestorage.com` |
| `R2_STATIC_ORIGIN` | `https://static.seokjun.kim` |
| `R2_ACCESS_KEY_ID` | R2 S3 access key ID |
| `R2_SECRET_ACCESS_KEY` | R2 S3 secret access key |

Disco's pre-deploy hook runs `publishstatic` and then `migrate --noinput`
against PostgreSQL. It publishes a separate R2 prefix per deployment, verifies
that an asset is publicly accessible, and stops the deployment if either step
fails. The web container builds its local manifest from the same image and
serves URLs under that deployment's R2 prefix.
Keep static releases available for as long as their deployments can be rolled
back. Rollback of application code does not undo database migrations.

## First login and DNS cutover

Create the owner account once the first deployment is live:

```sh
disco run --project mataroa-seokjun "/app/.venv/bin/python manage.py createsuperuser"
```

Use the Mataroa dashboard to set the owner's custom domain. Test the post list,
an individual post, RSS, login, publishing, and the Django admin's R2 assets
on staging. Once ready, point `vietnam.seokjun.kim` to the Disco server, add it to
the project, and set it as the owner's final custom domain. The original
site's posts and images are not imported by this setup.
