# Deploying a personal Mataroa blog with Disco and R2

## Disco project

Create a Disco project linked to the GitHub repository. Disco builds the image
and runs the deployment when the configured branch changes.

```sh
disco projects:add --name mataroa-seokjun --github colus001/mataroa --branch main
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

## R2

Connect `static-life.seokjun.kim` as the public custom domain of
`mataroa-blog-seokjun-static`. Issue an R2 Object Read & Write key scoped to that
bucket. Set the following **Disco project environment variables**:

| Variable | Value |
| --- | --- |
| `R2_BUCKET` | `mataroa-blog-seokjun-static` |
| `R2_ENDPOINT` | The bucket's S3 API endpoint, e.g. `https://<account-id>.r2.cloudflarestorage.com` |
| `R2_STATIC_ORIGIN` | `https://static-life.seokjun.kim` |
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
on staging. Once ready, point `life.seokjun.kim` to the Disco server, add it to
the project, and set it as the owner's final custom domain. The original
site's posts and images are not imported by this setup.
