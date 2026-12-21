# Deploying BlueHex to Google Cloud Run

This guide deploys the API container to **Cloud Run**, with the image stored in
**Artifact Registry** and a managed **Postgres** database: either **Neon** (option A,
free tier, simplest) or **Cloud SQL** (option B, everything inside GCP).

> Nothing here has been executed yet. Every command creates or changes billable cloud
> resources, so review the variables first.

## 0. Prerequisites and variables

- A GCP project with billing enabled, and the [`gcloud` CLI](https://cloud.google.com/sdk/docs/install) logged in (`gcloud auth login`).
- Docker, if you build locally (step 3b).

```bash
export PROJECT_ID="your-project-id"
export REGION="southamerica-east1"          # São Paulo; or us-central1, europe-west1, ...
export REPO="bluehex"
export SERVICE="bluehex"
export TAG="v0.1.0"
export IMAGE="$REGION-docker.pkg.dev/$PROJECT_ID/$REPO/api:$TAG"

gcloud config set project "$PROJECT_ID"
gcloud config set run/region "$REGION"
```

## 1. Enable the APIs

```bash
gcloud services enable \
  run.googleapis.com \
  artifactregistry.googleapis.com \
  cloudbuild.googleapis.com \
  secretmanager.googleapis.com
# Only for option B (Cloud SQL):
gcloud services enable sqladmin.googleapis.com
```

## 2. Create the Artifact Registry repository

```bash
gcloud artifacts repositories create "$REPO" \
  --repository-format=docker \
  --location="$REGION" \
  --description="BlueHex images"
```

## 3. Build and push the image

**3a. Cloud Build** (no local Docker needed):

```bash
gcloud builds submit --tag "$IMAGE" .
```

**3b. Local build** (Cloud Run needs `linux/amd64`, so pass `--platform` on Apple Silicon):

```bash
gcloud auth configure-docker "$REGION-docker.pkg.dev"
docker build --platform linux/amd64 -t "$IMAGE" .
docker push "$IMAGE"
```

## 4. Database

The app reads one variable, `DATABASE_URL`. `postgres://` and `postgresql://` URLs are
rewritten to the `postgresql+psycopg://` driver automatically. Keep the URL in
**Secret Manager**, never in plain environment variables or in the repo.

### Option A: Neon (serverless Postgres)

1. Create a project at <https://neon.tech> (choose the region closest to `$REGION`).
2. Copy the connection string, which looks like
   `postgresql://USER:PASSWORD@ep-xxxx.REGION.aws.neon.tech/neondb?sslmode=require`.
3. Store it as a secret:

```bash
printf '%s' 'postgresql://USER:PASSWORD@HOST/neondb?sslmode=require' | \
  gcloud secrets create bluehex-database-url --data-file=-
```

### Option B: Cloud SQL for PostgreSQL

```bash
export SQL_INSTANCE="bluehex-pg"
export DB_PASSWORD="$(openssl rand -base64 24)"

gcloud sql instances create "$SQL_INSTANCE" \
  --database-version=POSTGRES_16 \
  --edition=ENTERPRISE --tier=db-f1-micro \
  --region="$REGION" \
  --storage-size=10GB
gcloud sql databases create bluehex --instance="$SQL_INSTANCE"
gcloud sql users create bluehex --instance="$SQL_INSTANCE" --password="$DB_PASSWORD"

export INSTANCE_CONN="$PROJECT_ID:$REGION:$SQL_INSTANCE"
# Cloud Run reaches Cloud SQL through a Unix socket mounted at /cloudsql/<connection name>.
printf '%s' "postgresql+psycopg://bluehex:$DB_PASSWORD@/bluehex?host=/cloudsql/$INSTANCE_CONN" | \
  gcloud secrets create bluehex-database-url --data-file=-
```

When deploying (step 6), add `--add-cloudsql-instances "$INSTANCE_CONN"`. The runtime
service account also needs `roles/cloudsql.client`.

### Allow Cloud Run to read the secret

Cloud Run uses the Compute Engine default service account unless you set another one:

```bash
export PROJECT_NUMBER="$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')"
export RUN_SA="$PROJECT_NUMBER-compute@developer.gserviceaccount.com"

gcloud secrets add-iam-policy-binding bluehex-database-url \
  --member="serviceAccount:$RUN_SA" --role="roles/secretmanager.secretAccessor"
# Option B only:
gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:$RUN_SA" --role="roles/cloudsql.client"
```

## 5. Run the migrations (once per schema change)

By default the container runs `alembic upgrade head` at startup. That is fine for one
instance, but with several instances starting at once they would race. The safer pattern
is a one-off **Cloud Run job**, with startup migrations turned off on the service:

```bash
gcloud run jobs create bluehex-migrate \
  --image="$IMAGE" \
  --command=alembic --args=upgrade,head \
  --set-secrets=DATABASE_URL=bluehex-database-url:latest \
  --max-retries=1
  # Option B: add  --set-cloudsql-instances="$INSTANCE_CONN"

gcloud run jobs execute bluehex-migrate --wait
```

For later releases: `gcloud run jobs update bluehex-migrate --image="$IMAGE"`, then execute it again.

## 6. Deploy the service

The search is **CPU-bound**: each move uses one core for up to `BLUEHEX_MAX_TIME_BUDGET`
seconds. Keep per-instance concurrency low and let Cloud Run add instances instead.

```bash
gcloud run deploy "$SERVICE" \
  --image="$IMAGE" \
  --allow-unauthenticated \
  --port=8080 \
  --cpu=1 --memory=512Mi \
  --concurrency=4 \
  --min-instances=0 --max-instances=3 \
  --timeout=60 \
  --set-env-vars=BLUEHEX_MAX_TIME_BUDGET=5,BLUEHEX_DEFAULT_TIME_BUDGET=1,BLUEHEX_RUN_MIGRATIONS=false \
  --set-secrets=DATABASE_URL=bluehex-database-url:latest
  # Option B: add  --add-cloudsql-instances="$INSTANCE_CONN"
```

Notes:

- Cloud Run injects `PORT`, and the image's `CMD` already listens on `$PORT`.
- With `--cpu=2` you can set `BLUEHEX_EXECUTOR=process`, so two searches run truly in
  parallel (threads share the GIL).
- `--max-instances` caps the cost if the public endpoint gets hammered. Lower
  `BLUEHEX_MAX_TIME_BUDGET` to make each request cheaper.
- `BLUEHEX_CORS_ORIGINS=https://your-frontend.example` is only needed for a frontend on
  another domain; the built-in board at `/` is same-origin.

## 7. Verify

```bash
URL="$(gcloud run services describe "$SERVICE" --format='value(status.url)')"
curl -s "$URL/health"
curl -s -X POST "$URL/v1/move" -H 'Content-Type: application/json' \
  -d '{"board":[[0,0,0],[0,1,0],[0,0,0]],"player":-1,"time_budget":0.5}'
echo "Play in the browser: $URL/   ·   API docs: $URL/docs"
```

Logs: `gcloud run services logs read "$SERVICE" --limit=50`.

## 8. Updates and rollback

```bash
export TAG="v0.1.1"; export IMAGE="$REGION-docker.pkg.dev/$PROJECT_ID/$REPO/api:$TAG"
gcloud builds submit --tag "$IMAGE" .
gcloud run deploy "$SERVICE" --image="$IMAGE"

# Roll back to a previous revision:
gcloud run revisions list --service="$SERVICE"
gcloud run services update-traffic "$SERVICE" --to-revisions=REVISION_NAME=100
```

## 9. Clean up

```bash
gcloud run services delete "$SERVICE"
gcloud run jobs delete bluehex-migrate
gcloud secrets delete bluehex-database-url
gcloud artifacts repositories delete "$REPO" --location="$REGION"
gcloud sql instances delete "$SQL_INSTANCE"     # option B
```

## Optional: deploy from GitHub Actions

Use [Workload Identity Federation](https://github.com/google-github-actions/auth#preferred-direct-workload-identity-federation)
(no JSON keys) with `google-github-actions/auth` and `google-github-actions/deploy-cloudrun`,
and trigger it on tags (`v*`) after the CI workflow passes. It is not set up in this repo
yet, because it needs project-specific identities.
