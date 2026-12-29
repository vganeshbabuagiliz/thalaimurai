# Thalaimurai — VM hosting feasibility and cost proposal

**Decision update, 28 December:** owner chose **D2als_v6 (2 vCPU / 4 GiB)** and authorized Docker UI/API + Key Vault preparation. This supersedes the D2as recommendation below; retain the tables as the original comparison. See [deployment runbook](../deploy/vm/README.md) and ADR-11. PostgreSQL and live provisioning/deployment remain pending. D2als compute was about INR 3,527/month in the checked Central India retail comparison; other cost assumptions remain conditional.

Evaluated 28 December 2026. The owner proposed a VM with Docker for UI/API, Key Vault for secrets, separate test/production Blob storage and DNS under `agiliztech.ai`. PostgreSQL selection is pending the owner's check. This records an evaluated proposal, not deployment authorization or a replacement of the approved architecture baseline.

## Recommendation

For a small initial deployment, use one Linux x86-64 VM running Docker Compose with reverse proxy, production Next.js and FastAPI containers. Keep PostgreSQL external for this estimate. Build images in CI or on a development machine and pull immutable image versions onto the VM. Keep the API running continuously for its in-process job worker. This is a single-server design with downtime during a host failure or maintenance; it is not high availability.

Recommended worked example: `Standard_D2as_v6`, 2 vCPUs / 8 GiB RAM, Ubuntu LTS, 64 GiB Standard SSD LRS OS disk and one Standard static IPv4 address. Region: **Central India for comparison**, subject to the actual PostgreSQL location. This sizing is an engineering estimate for light traffic, not a load-tested concurrency promise. Sarvam runs the models externally, so this app does not need local inference/GPU resources.

## VM comparison and checked quota

Microsoft Retail Prices API was queried live for Linux pay-as-you-go Consumption meters in Central India, excluding Windows, Spot, Low Priority and Cloud Services product meters. Monthly compute estimates use 730 running hours. INR values are Microsoft's reference estimates, not an MCPP invoice or a currency/tax guarantee.

| Single-VM option | vCPU / RAM | INR/hour | Compute INR/month | USD/month | MCPP family quota remaining | Fit |
|---|---|---:|---:|---:|---|---|
| `Standard_B2ls_v2` | 2 / 4 GiB | 4.1623 | 3,038.48 | 32.70 | 4 vCPUs (6 used / 10 limit) | Cheapest of these currently quota-eligible choices; CPU credits can limit sustained processing. |
| `Standard_D2als_v6` | 2 / 4 GiB | 4.8313 | 3,526.85 | 37.96 | 10 vCPUs (10 used / 20 limit) | Continuous CPU with a smaller memory allowance. |
| `Standard_D2as_v6` | 2 / 8 GiB | 5.4445 | 3,974.48 | 42.78 | 2 vCPUs (8 used / 10 limit) | Recommended: about INR 448/month more than the 4 GiB D option for twice the RAM. |

Read-only `az vm list-usage` check used MCPP Subscription `56972039-a3c4-47b2-9550-789b045d0753`, Central India. The exact returned quota names were `standardBsv2Family`, `standardDalv6Family`, `standardDav6Family` and regional `cores`. Regional total was 30 / 52 vCPUs, leaving 22. One recommended VM would consume the remaining 2-vCPU Dasv6 family allowance; additional VMs in that family need more quota or a different choice. Quota and actual allocation capacity are separate checks. The full regional SKU catalog requests were stopped after prolonged execution; per-SKU restrictions/zone allocation were not established and must be checked before provisioning. No deployment/role-assignment permissions were tested.

The cheaper AMD `B2als_v2` and older `D2as_v5` were also priced, but their Central India family quota limits were zero in this subscription. They are not the immediate deployment recommendation. East US prices were fetched for comparison but do not determine this Central India proposal; the final region should follow database location, latency and regional availability.

## Supporting costs

Live Central India retail INR meters:

| Item | Assumption | Estimated INR/month |
|---|---|---:|
| Recommended VM | Linux PAYG, 730 hours | 3,974.48 |
| OS disk | Standard SSD E6 LRS, 64 GiB, base disk meter | 490.56 |
| Public IP | Standard IPv4 Static Public IP, INR 0.4645/hour × 730 | 339.09 |
| Blob capacity across test/prod | Example 20 GB total, Hot LRS, first storage tier at INR 1.8582/GB-month | 37.16 |
| Key Vault Standard | Example 10,000 operations at INR 2.7873/10K | 2.79 |
| Blob transactions | Example 10K Hot LRS writes plus 10K reads | 5.52 |
| Reference subtotal | Above assumptions only | **4,849.60** |

Use **INR 5,000–5,500/month** as a provisional light-use planning allowance, excluding PostgreSQL, Sarvam, tax, registry, paid backup/monitoring products and substantial data egress. Disk transactions, retention/version copies, logs and operation volumes can add charges; the allowance is not a capped quote. Existing MCPP credits/discounts and actual billing currency were not inspected. If cost is paramount, the B2ls_v2 option reduces compute by about INR 936/month with less RAM and burstable CPU. Recommended VM compute alone is about INR 131 per running day. Deallocation stops VM compute billing but disk/network resources may still incur charges; do not deallocate while judges need the submitted URL.

## Proposed service layout

```mermaid
flowchart LR
    Browser[Browser / PWA] --> DNS[thalaimurai.agiliztech.ai]
    DNS --> Proxy[Caddy HTTPS on VM]
    subgraph VM[One Linux VM / Docker Compose]
        Proxy --> Web[Next.js UI]
        Proxy --> API[FastAPI + job worker]
    end
    Identity[VM managed identity] --> Vault[Key Vault]
    Vault --> Bootstrap[Host startup secret loading]
    Bootstrap --> API
    API --> PG[External PostgreSQL + AGE]
    API --> Prod[Private production Blob]
    API --> Sarvam[Sarvam APIs]
    Local[Local test API] --> Test[Private test Blob]
```

- DNS: proposed `thalaimurai.agiliztech.ai` A record to the VM's static IP, preserving the existing domain/site. Caddy can manage HTTPS certificate issuance/renewal after DNS and reachability are configured. Use same-origin `/api/*` routing; UI/API service ports remain internal to Compose. Administration access policy remains to be chosen.
- Key Vault: enable the VM system-assigned managed identity and grant secret-read access to this application's production vault. Proposed low-change integration: a host startup service retrieves the needed secrets and provides them to the API process, with fail-closed startup and deliberate reload/restart for rotation. No cloud credential is needed in the UI image. Separate test/prod vaults are recommended for environment separation.
- Current code reads environment variables and has no Key Vault loader. Creating a vault alone will not connect it. Keep existing environment contracts by fetching the storage connection string, Sarvam key, session secret, OIDC client secret and database credential from the vault. Direct managed-identity Blob auth remains an optional adapter change; the existing Blob adapter uses a connection string.
- Storage: use two separate StorageV2 accounts, one for cloud-connected local testing and one for production, each with a private container and independent access/retention settings. Hot LRS is the cost basis above, subject to the owner's redundancy/retention decision. Local testing still runs on the development machine; a second VM is not required by this proposal. Azurite can remain the routine emulator.
- Identity/containers: VM managed identity is a VM-level boundary, not an automatic per-container identity boundary. Host-side vault retrieval keeps the initial integration simple; isolate the UI from application secrets and verify any chosen container-to-metadata access controls.
- PostgreSQL: still unresolved. It must provide compatible native AGE behavior and controlled runtime permissions. The host cannot complete full app acceptance without this database. Hosting PostgreSQL on the same VM would change this cost/sizing/backup assessment.
- Managed OIDC remains a separate open private-family sign-in requirement. A fictional read-only guest showcase can run without OIDC after its database/storage/native graph fixture is provisioned.

## Remaining implementation before this can run

Dockerfiles/Compose production definitions; reverse-proxy configuration; image build/distribution and rollback; VM managed identity/Key Vault bootstrap; persistent proxy certificate data; startup/restart and log rotation; exact gateway upload/time limits; migrations and restricted AGE verification; guest seed; dependency checks beyond static `/api/health`; hosted/device P0 acceptance. VM creation, DNS changes, vault/storage provisioning and deployment are not performed by this evaluation.

## Evidence and primary references

Local ignored research evidence is under `.local/infra-research/`: Central India quotas, Intel/v6 VM prices and supporting disk/IP/Blob/vault meters. Public source requests contained no application keys.

- [Docker Compose in production](https://docs.docker.com/compose/how-tos/production/).
- [Microsoft Bsv2 specifications and CPU credits](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/general-purpose/bsv2-series).
- [Microsoft Dalsv6 specifications](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/general-purpose/dalsv6-series), [Dasv6 specifications](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/general-purpose/dasv6-series).
- [Azure Retail Prices API](https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices). Endpoint `https://prices.azure.com/api/retail/prices`, region `centralindia`, currencies `USD`/`INR`, `priceType eq 'Consumption'`; select the matching Virtual Machines Linux product rather than Cloud Services/Windows/Spot meters.
- [Quota versus capacity](https://learn.microsoft.com/en-us/azure/virtual-machines/quotas).
- [Linux VM managed identity access to Key Vault](https://learn.microsoft.com/en-us/entra/identity/managed-identities-azure-resources/tutorial-linux-managed-identities-vm-access), [Key Vault environment separation](https://learn.microsoft.com/en-us/azure/key-vault/general/secure-key-vault).
- [Blob isolation models](https://learn.microsoft.com/en-us/azure/architecture/guide/multitenant/service/blob-storage), [VM identity metadata boundary](https://learn.microsoft.com/en-us/azure/virtual-machines/instance-metadata-service).
- [Caddy automatic HTTPS](https://caddyserver.com/docs/automatic-https), [VM states and billing](https://learn.microsoft.com/en-us/azure/virtual-machines/states-billing).
