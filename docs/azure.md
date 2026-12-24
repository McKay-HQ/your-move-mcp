# Deploy to Azure

`.github/workflows/deploy.yml` deploys `main` to Azure each time CI passes on it. It builds the image, pushes it to GitHub Container Registry, signs in to Azure through OIDC, and applies [`infra/main.bicep`](../infra/main.bicep):

- A Container App that serves `https://yourmove.mckayhq.com/mcp`, and the same server at its own Azure address. It scales to zero when idle. The first request after a quiet spell waits a few seconds while it starts.
- A free-tier Azure DocumentDB cluster for games: 32 GB, no high availability or backups, paused after 60 days without use. There is one free cluster per subscription.
- Logs capped at 0.1 GB a day, inside the free monthly allowance, and a $5 monthly budget that emails you at 80% of actual or 100% of forecast spend.

Run the one-time setup below once, from the repository root.

## 1. Sign in to Azure in a container

The Azure CLI runs in its own container. The named volume keeps the sign-in between runs.

```sh
docker run --rm -it -v azure-cli:/root/.azure -v "$PWD:/repo" -w /repo mcr.microsoft.com/azure-cli
az login --use-device-code
az account show --query "{subscription: id, tenant: tenantId}"
```

## 2. Create the resource group and the deploy identity

Still in the container. The identity can deploy only to the `your-move` resource group, and only from `main` of this repository.

GitHub names the repository in its OIDC subject by owner and repository ID as well as by name, so a new repository that reuses the name cannot deploy. For a fork, replace both IDs with the ones `gh api repos/<owner>/<repo> --jq '"\(.owner.id) \(.id)"'` prints on the host.

```sh
for provider in Microsoft.App Microsoft.OperationalInsights Microsoft.DocumentDB Microsoft.Consumption Microsoft.ManagedIdentity; do
  az provider register --namespace "$provider"
done
az group create --name your-move --location eastus
az identity create --resource-group your-move --name your-move-deploy
az identity federated-credential create --resource-group your-move --identity-name your-move-deploy --name github-main \
  --issuer https://token.actions.githubusercontent.com --subject repo:McKay-HQ@344117873/your-move-mcp@1475742556:ref:refs/heads/main \
  --audiences api://AzureADTokenExchange
az role assignment create --role Contributor --assignee-principal-type ServicePrincipal \
  --assignee-object-id "$(az identity show --resource-group your-move --name your-move-deploy --query principalId --output tsv)" \
  --scope "$(az group show --name your-move --query id --output tsv)"
az identity show --resource-group your-move --name your-move-deploy --query clientId --output tsv
```

## 3. Give GitHub the IDs, the database password and the alert address

On the host, with the IDs from steps 1 and 2. None of the IDs are secrets. The alert address is a secret only so it stays off the public repo page. The password is generated and stored without being shown; if you ever need it, generate a new one and redeploy.

```sh
gh variable set AZURE_SUBSCRIPTION_ID --body "<subscription>"
gh variable set AZURE_TENANT_ID --body "<tenant>"
gh variable set AZURE_CLIENT_ID --body "<clientId>"
gh secret set ALERT_EMAIL --body "<your email>"
openssl rand -base64 48 | tr -dc 'A-Za-z0-9' | head -c 32 | gh secret set DATABASE_PASSWORD
```

## 4. Check the template before the first deploy

Back in the Azure CLI container. Validation creates nothing, but catches a value Azure rejects, such as the free cluster tier.

```sh
IMAGE=ghcr.io/mckay-hq/your-move-mcp:check DATABASE_PASSWORD=Check1234567890abcd ALERT_EMAIL=check@example.com \
  az deployment group validate --resource-group your-move --parameters infra/main.bicepparam
```

## 5. Deploy

Run **Deploy** from the repository's Actions tab, or `gh workflow run deploy.yml`. The first run takes about 15 minutes, mostly for the database. The first image push creates a private package, which Azure cannot pull: open the `your-move-mcp` package under the organization's **Packages**, set its visibility to public, and run the workflow again.

The run's summary shows the MCP URL at the Azure address. Add it, or the custom domain's URL once step 6 is done, to claude.ai or ChatGPT as a custom connector with no sign-in, as in [Claude and ChatGPT](web-hosts.md).

## 6. Add the custom domain

The template expects the domain and its certificate to exist already, and Azure issues the certificate only once the domain is on the app. For a first deploy, or a fork with its own domain:

1. In `infra/main.bicep`, remove the `certificate` resource and the `customDomains` list, and set `customDomain` to your domain. Deploy as in step 5.
2. In the Azure portal, open the `your-move` Container App, then **Custom domains**, and add the domain with a managed certificate. Azure shows the two DNS records to create. For a subdomain, they are a `CNAME` to the app's Azure address and a `TXT` record at `asuid.<subdomain>`.
3. In the `your-move-env` environment, open **Certificates**, then **Managed certificates**, and copy the certificate's name.
4. Restore the `certificate` resource with that name, and the `customDomains` list. Deploy again.

Do not deploy between steps 2 and 4: a deploy drops any domain the template leaves out. The workflow checks only the Azure address, so check `https://<your domain>/mcp` yourself. If the server answers `421`, the domain is missing from `PUBLIC_HOST`.

## Security notes

- The workflow signs in with a short-lived OIDC token, so the repository stores no Azure credentials. The database password and alert address are the only stored secrets.
- DocumentDB gives database users cluster-wide roles only, so access cannot be narrowed to the games collection. The cluster holds nothing but this app's games.
- The Consumption plan has no fixed outbound address, so the cluster's firewall allows Azure services. The password protects it.
