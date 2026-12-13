# Deployment

## V3 public deployment readiness

The two-document replay has been tested in a static HTTP server and can be served by an ordinary static host. It contains recorded examples and supports local navigation and report export. The live deployment was verified privately with PostgreSQL and the existing dependency image mounting the V3 application, build and models. A clean V3 image build and externally hosted live service have not been verified. Public live operation still requires a host, TLS, database backups and operational load testing. No public service was provisioned.

The supported local topology uses Docker Compose with three services. PostgreSQL has a persistent volume and no published port. Only the API publishes HTTP. The source archive includes the trained bundle, frozen capture, frontend build inputs and dependency locks. The worker and API share the same non-root container image.

The README quick start applies to laptops with Docker and BuildKit. In a network with a custom trusted TLS proxy, supply your organization’s approved CA bundle at build time. The Dockerfile accepts an optional BuildKit secret.

```sh
python3 -m scripts.configure
docker build --secret id=proxy_ca,src=/path/to/approved-ca-bundle.pem -t flowguard-local:1.0 .
docker compose up -d --no-build
docker compose ps
curl -fsS http://127.0.0.1:3000/ready
```

The private cloud preview publishes port 3000 behind the environment's authenticated HTTPS gateway. Its API uses Secure cookies. Local deployment binds only to 127.0.0.1 and defaults to HTTP-compatible development cookies. Persistent deployment outside the workspace requires a provider account, TLS, an externally managed secret and a PostgreSQL backup plan. No public repository or paid hosting resources were created.

For a controlled deployment, set BIND_ADDRESS and PORT to match the reverse proxy, SECURE_COOKIES=true for HTTPS and REGISTRATION=false when new private accounts are unnecessary. Keep a single API process until rate limits are shared. Use one worker lease per database. Do not expose its checkout endpoints. Verify readiness, a replay investigation, private lab start/expiry/recovery, key revocation and a report download after each release.

The CI workflow installs the locked runtime, builds the console, tests the API on PostgreSQL and runs a Chromium investigation. The workflow file was validated through its individual local commands. It has no remote CI run because the source was delivered privately.

Review KNOWN_ISSUES.md before opening the service to additional users. Restore testing, shared quotas and the organization’s security review precede a production rollout.

## Public portfolio edition

The release archive includes a ready-to-serve `portfolio/` directory. Open it with any static web server. A browser verified landing, recorded incidents, model evaluation, search, trace waterfall and report export while requesting only `index.html` and `replay.html`. The full Docker deployment retains live fault controls and private application registration. The public edition contains neither a backend nor private workspace data.

```sh
python3 -m http.server 4173 --bind 127.0.0.1 --directory portfolio
```

Visit http://127.0.0.1:4173. Rebuild the export from a running local FlowGuard instance with `cd web && npm ci && npm run build && cd ..`, then `python3 -m scripts.export_replay --port 3000 --output runtime/public-site`. For a direct file on an unmanaged computer, the console is self-contained in replay.html. Managed Chrome here blocks file:// navigation by policy; the local HTTP path was verified.

**Hosting selection.** Cloudflare Pages Direct Upload fits the read-only edition. The checked provider limits allow 20,000 files per Free-plan site and 25 MiB per asset. The release uses two HTML files, approximately 0.27 and 1.23 MiB. No application CPU, worker or database runs on that host. One short measured full-lab run sampled API RSS near 167 MiB, worker RSS near 143 MiB and a roughly 12 MB database. Mean application CPU over the 12-second sample was 0.013 API cores and 0.053 worker cores. These observations exclude PostgreSQL process memory and are not a sizing study for a multi-tenant service. [Cloudflare Pages limits](https://developers.cloudflare.com/pages/platform/limits/)

After the owner authorizes public publication, sign in to the intended Cloudflare account, create a Direct Upload Pages project, choose its actual unique name and upload just the two files in portfolio/. With an already-created project and an authenticated Wrangler CLI, the equivalent command is below. The source archive, .env, database dump and application workspace must stay out of the upload directory. Verify the public landing, a trace and a report after upload. No provider account was used and no public URL was issued during this audit. [Direct Upload documentation](https://developers.cloudflare.com/pages/get-started/direct-upload/)

```sh
npx wrangler pages deploy portfolio --project-name YOUR_EXISTING_PROJECT
```
