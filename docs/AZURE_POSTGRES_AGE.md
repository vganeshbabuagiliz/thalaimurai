# Enable AGE on Azure PostgreSQL Flexible Server

Commands for the selected server administrator. Not executed. Changes to shared_preload_libraries require a server restart affecting every database: arrange the existing shared-server maintenance approval first.

```powershell
$Sub = '56972039-a3c4-47b2-9550-789b045d0753'
$Rg = '<postgres-resource-group>'
$Server = '<postgres-server-name>'
az postgres flexible-server show --subscription $Sub -g $Rg -n $Server --query version -o tsv

foreach ($Name in @('azure.extensions', 'shared_preload_libraries')) {
    $Text = az postgres flexible-server parameter show --subscription $Sub -g $Rg --server-name $Server --name $Name -o json
    if ($LASTEXITCODE -ne 0) { throw 'Parameter read failed' }
    $Parameter = $Text | ConvertFrom-Json
    $AgeToken = @($Parameter.allowedValues -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ -ieq 'age' })
    if ($AgeToken.Count -ne 1) { throw "AGE not available in $Name; verify server/version support" }
    $Current = @($Parameter.value -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
    if ($Current -notcontains $AgeToken[0]) {
        $Value = (@($Current) + $AgeToken[0]) -join ','
        az postgres flexible-server parameter set --subscription $Sub -g $Rg --server-name $Server --name $Name --value $Value
        if ($LASTEXITCODE -ne 0) { throw 'Parameter update failed' }
    }
}
# Run only in the approved maintenance window if preload changed/pending restart:
az postgres flexible-server restart --subscription $Sub -g $Rg -n $Server
```

If the PostgreSQL server is in another subscription, change Sub. Preserve all existing parameter entries; never replace the lists with AGE alone. Connect as the provisioning administrator to the dedicated target database (password prompted, not in command history):

```powershell
psql "host=$Server.postgres.database.azure.com port=5432 dbname=thalaimurai_db user=<administrator> sslmode=require" -W
```

Within psql:

```sql
SELECT current_database(), version();
SELECT name, default_version FROM pg_available_extensions WHERE name = 'age';
CREATE EXTENSION IF NOT EXISTS age CASCADE;
SELECT extname, extversion FROM pg_extension WHERE extname = 'age';
SET search_path = ag_catalog, "$user", public;
```

Do **not** execute LOAD 'age' on Azure Flexible Server: the server preloads it and Microsoft documents a privilege error from LOAD. Provisioning success does not establish runtime role permissions. Verify the selected application's restricted role separately.

Application compatibility: set `AGE_PRELOADED=1` for Azure Flexible Server. The graph connection skips LOAD while retaining scoped search_path and timeout. Compose defaults to this Azure mode. Local/self-hosted connections default to `AGE_PRELOADED=0`. Hosted app-role graph acceptance still requires a real connection; server extension installation alone does not establish it.

Source: [Microsoft AGE setup](https://learn.microsoft.com/en-us/azure/postgresql/azure-ai/generative-ai-age-overview).
