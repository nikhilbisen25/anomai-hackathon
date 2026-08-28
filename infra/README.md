# AnomAI infrastructure

Terraform for two environments — `staging` and `demo` — built from one shared
module. Single region, parameterized, default `asia-south1`. No project ID
appears anywhere in this tree.

```
infra/
  modules/anomai/          shared module: everything below is created here
    main.tf                locals, API enablement, Artifact Registry
    bigquery.tf            dataset + raw_telemetry, normalized_metrics, anomalies, audit_log
    pubsub.tf              telemetry topic, push subscription, dead-letter topic + subscription
    cloudrun.tf            api, frontend, ingestion-consumer
    iam.tf                 one service account per service, least-privilege bindings
    secrets.tf             Secret Manager containers (values never committed)
    cloudbuild_trigger.tf  optional push-to-main trigger
    variables.tf outputs.tf versions.tf
  envs/staging/            min_instances 0 everywhere; owns the CI deployer SA
  envs/demo/               min_instances 1 on frontend and api; no CI
```

## Quick start

```bash
cd infra/envs/staging
cp terraform.tfvars.example terraform.tfvars   # then set project_id
terraform init
terraform apply
terraform output
```

Then inject the real secret values (Terraform only creates placeholders):

```bash
terraform output -json secret_injection_commands | jq -r '.[]'
```

Then run the build once to replace the placeholder containers:

```bash
gcloud builds submit --config cloudbuild.yaml \
  --substitutions="$(cd infra/envs/staging && terraform output -json cloudbuild_substitutions \
    | jq -r 'to_entries|map("\(.key)=\(.value)")|join(",")')"
```

`demo` is identical except you point it at a specific image:

```bash
cd infra/envs/demo
terraform apply -var api_image=... -var frontend_image=... -var ingestion_consumer_image=...
```

## What each environment gets

| | staging | demo |
|---|---|---|
| `api` min instances | 0 | **1** |
| `frontend` min instances | 0 | **1** |
| `ingestion-consumer` min instances | 0 | 0 |
| BigQuery partition expiry | 30 days | 90 days |
| Cloud Build deployer SA | yes | no |
| Deployed by CI | yes | no — promoted by hand |

Every resource is suffixed with the environment name, so both environments can
live in one project or in separate projects without changing any code.

## Least privilege

| Identity | Holds |
|---|---|
| `anomai-api-<env>` | `bigquery.dataEditor` **on the dataset only**, `bigquery.jobUser`, `pubsub.publisher` **on the telemetry topic only**, `secretmanager.secretAccessor` **per secret**, `aiplatform.user` |
| `anomai-ingest-<env>` | `bigquery.dataEditor` **on the dataset only**, `secretmanager.secretAccessor` **per secret**. No `jobUser` (it streams, it does not run jobs) and no Pub/Sub roles (push delivery authenticates as the push SA) |
| `anomai-fe-<env>` | **nothing.** The frontend serves static files and proxies `/api`; it needs no Google API access |
| `anomai-psh-<env>` | `run.invoker` **on the ingestion-consumer only** |
| `anomai-deployer-<env>` | `artifactregistry.writer` **on this environment's repo only**, `run.developer`, `logging.logWriter`, `iam.serviceAccountUser` **on the three runtime SAs only** |

No service runs as the Compute Engine default service account. `run.developer`
rather than `run.admin` means CI can ship revisions but cannot rewrite IAM
policy on the services.

The ingestion-consumer has `INGRESS_TRAFFIC_ALL` because Pub/Sub push originates
outside the VPC and is not classified as internal traffic. It is protected by
IAM instead: only the push SA holds `run.invoker`, and it carries no `allUsers`
binding.

## Secrets

Terraform owns the secret **container** and its IAM. It never owns the value.

Each secret gets one bootstrap version containing a placeholder, because Cloud
Run refuses to deploy a revision whose secret env var resolves to no version —
without it the first apply after a destroy would fail. `ignore_changes =
[secret_data]` then means the real value, injected out of band, survives every
later apply and is never read into state or into the repo.

```bash
printf %s "$GEMINI_API_KEY" \
  | gcloud secrets versions add anomai-gemini-api-key-staging --project "$PROJECT_ID" --data-file=-
```

Add or rename entries via the `secrets` variable — the map value is the env var
name injected into the api and ingestion-consumer containers.

---

# Reproducibility report

The requirement was that `terraform destroy && terraform apply` produce a
working environment, verified by reading the outputs.

**Verification actually performed.** Terraform and gcloud are not installed on
this machine, so `terraform validate`, `plan`, `apply` and `destroy` were **not
run**. Nothing below is a claim that a real apply succeeded. What was checked
statically, across all 16 `.tf` files:

- delimiter balance and heredoc/string termination — clean
- duplicate block labels within each directory — none
- every `var.*`, `local.*` and resource reference resolves to a declaration —
  31 module variables, 26 outputs, 41 resources, no dangling references
- every `module.anomai.*` an environment reads exists as a module output, and
  every module input an environment passes is a declared variable
- dependency graph: 42 nodes, 84 edges, **no cycles**
- `cloudbuild.yaml` parses as YAML; all 10 step IDs and every `waitFor`
  reference resolve
- `services/ingestion_consumer/main.py` compiles

## Round-trips cleanly

Four provider defaults would each have broken `destroy` on their own. All are
overridden:

| Setting | Default | Here | Without it |
|---|---|---|---|
| `google_cloud_run_v2_service.deletion_protection` | `true` (provider v6) | `false` | `destroy` fails on all three services |
| `google_bigquery_table.deletion_protection` | `true` | `false` | `destroy` fails on all four tables |
| `google_bigquery_dataset.delete_contents_on_destroy` | `false` | `true` | `destroy` fails once any row exists |
| `google_project_service.disable_on_destroy` | `true` | `false` | APIs get switched off, orphaning anything else in the project |

Three ordering hazards on a fresh apply are handled explicitly:

- **Empty registry.** After a destroy the Artifact Registry repo is gone and
  recreated empty. Services would fail to start on a `:latest` tag that does not
  exist. Each image variable therefore defaults to a public placeholder
  (`us-docker.pkg.dev/cloudrun/container/hello`), and `ignore_changes` on the
  image field stops the next apply from reverting what Cloud Build deployed.
- **Pub/Sub OIDC.** The Pub/Sub service agent is created explicitly with
  `google_project_service_identity` and granted `serviceAccountTokenCreator`
  scoped to the push SA, rather than relying on the agent appearing lazily. The
  subscription `depends_on` both that grant and the `run.invoker` binding.
- **API enablement lag.** A `time_sleep` (default 90s) sits between
  `google_project_service` and everything downstream.

## Cannot be reproduced cleanly — read this

**1. The Cloud Build GitHub connection. Hard blocker.**
`google_cloudbuildv2_connection` requires a one-time interactive OAuth
authorization and installation of the Cloud Build GitHub App on the repository.
Neither is an API call, so it cannot be created by `terraform apply` from
nothing. It is modelled as a **pre-existing input** (`var.github_connection`,
default `null`), not as a managed resource. With the default, apply succeeds and
creates no trigger; `terraform output cloudbuild_trigger_name` returns `null`.
Authorize the connection once by hand, then set `github_connection` in
`terraform.tfvars`. It survives destroy/apply of this stack because this stack
does not own it.

Also note this repo's `origin` is `sso://agency-code/anomai-hackathon`, not
GitHub. If that stays the remote, use a Cloud Build **manual or Pub/Sub**
trigger instead — the `repository_event_config` block here is GitHub-specific.

**2. Real secret values are destroyed and not restored.**
`terraform destroy` deletes the Secret Manager secrets, and with them every
injected value. The next apply recreates them holding only the placeholder. The
environment comes up and serves traffic, but any code path that actually uses a
secret is broken until you re-inject. This is inherent to keeping values out of
Terraform — the alternative is committing them. **Re-run the injection commands
after every destroy/apply cycle.**

**3. Images are destroyed; services come back on the placeholder.**
Destroying the Artifact Registry repo deletes the images in it. After re-apply
all three services run `cloudrun/container/hello`: they start, pass health
checks, return 200, and serve none of the application. `terraform output
using_bootstrap_images` returns `true` — that is the signal. **Re-run Cloud
Build after every destroy/apply cycle.** So the round trip is reproducible, but
"working environment" means working *infrastructure*; the application needs one
CI run and one secret injection behind it.

**4. All data is lost.** BigQuery tables and Pub/Sub backlogs go with the
destroy. Expected, but worth stating: the demo environment has no seed step, so
after a destroy its dashboard is empty until telemetry is republished.

**5. Environment-preconditions that must already be true.**
`cloudresourcemanager.googleapis.com` and `serviceusage.googleapis.com` must
already be enabled for Terraform to enable anything else, and the caller needs
`roles/owner` or an equivalent set. A first-ever apply in a brand-new project may
also fail once on eventual consistency despite the `time_sleep`; a second apply
succeeds. Terraform is not idempotent against that lag, only tolerant of it.

**6. `allUsers` may be refused by org policy.** The `run.invoker` binding for
`allUsers` on api and frontend fails under
`constraints/iam.allowedPolicyMemberDomains`. Set
`api_allow_unauthenticated = false` / `frontend_allow_unauthenticated = false`
and front the services with IAP or a load balancer if that constraint is in
force.

## Reproduces without intervention

- Cloud Run service URLs are derived from service name, project and region, not
  randomly assigned, so `frontend`'s `API_BASE_URL` stays correct across a
  destroy/apply and the nginx proxy needs no rewiring.
- Service account emails, dataset ID, table IDs, topic, subscription and
  repository names are all deterministic functions of `environment` and
  `project_id`.
- The push subscription re-resolves the consumer URL on every apply; check
  `terraform output pubsub_push_endpoint`.

## Reading the outputs

```bash
terraform output using_bootstrap_images   # true  => Cloud Build has not run yet
terraform output cloud_run_min_instances  # demo must show api = 1, frontend = 1
terraform output pubsub_push_endpoint     # must end in /pubsub/push
terraform output bigquery_tables          # all four, fully qualified
terraform output service_accounts         # four distinct identities
terraform output cloudbuild_trigger_name  # null unless a GitHub connection was supplied
```

## Related changes outside this directory

- `deploy/Dockerfile.api`, `deploy/Dockerfile.frontend`,
  `deploy/Dockerfile.ingestion-consumer`, `deploy/nginx/default.conf.template` —
  the images `cloudbuild.yaml` builds.
- `services/ingestion_consumer/` — the Pub/Sub push consumer, which did not
  exist before.
- `.gcloudignore` — previously excluded `frontend/src/`, and had an unanchored
  `lib/` entry that also matched `frontend/src/lib/`. Both would have made the
  frontend build fail in Cloud Build. Fixed and anchored.
