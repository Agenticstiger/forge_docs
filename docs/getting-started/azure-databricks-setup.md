# Azure Databricks setup checklist

For the team that sets up Azure Databricks before a trial of Fluid Forge. Each line with a box is one task, so you can copy the page into a ticket or print it. It says what to create, what to switch on or off, and what to send back. Microsoft's pages, linked at each step, are the reference for the Azure and Databricks steps. Once the environment exists, Fluid Forge deploys into it from a contract: see the [Databricks provider](../providers/databricks.md).

## 1. Two environments

- ☐ Plan **two environments**: a sandbox for simulated data, and a separate one for your own data. Two workspaces separate them most clearly. Two catalogs in one workspace are the lighter option, if your security team accepts them.
- ☐ Create each workspace on the **Premium** pricing tier ([create a workspace](https://learn.microsoft.com/en-us/azure/databricks/admin/workspace/create-workspace)). Unity Catalog needs it ([metastore requirements](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/create-metastore)).
- ☐ Check that **Unity Catalog** is on. Each workspace is attached to a metastore, and a region has one metastore. An account admin checks that the workspace's region has one and that the workspace is assigned to it, and creates and assigns one if not. Microsoft says an account created after 9 November 2023 gets one automatically ([Unity Catalog design](https://learn.microsoft.com/en-us/azure/databricks/lakehouse-architecture/deployment-guide/unity-catalog)).

## 2. Region

- ☐ Pick **one Azure region** for both environments. A metastore serves only the workspaces in its own region.
- ☐ Check what the region supports: serverless compute, AI functions, and each AI feature you plan to allow. Microsoft lists them by region ([features by region](https://learn.microsoft.com/en-us/azure/databricks/resources/feature-region-support)). Features that follow a Geo, an Azure geography, are in the [Designated Services](https://learn.microsoft.com/en-us/azure/databricks/resources/designated-services) table, which marks the ones available only with cross-Geo processing on.
- ☐ Write down every feature you need that is available **only with cross-Geo processing**. With it on, content can be processed in another Geo, and your security team has to approve that. An account admin controls it with **Enforce data processing within workspace Geography for Designated Services**, in the account console under the workspace's Security and compliance tab ([data residency](https://learn.microsoft.com/en-us/azure/databricks/resources/databricks-geos)).

## 3. Storage

- ☐ Choose where the data lives. **Default storage** is managed by Azure Databricks, and a catalog on it can only be created in a serverless workspace ([default storage](https://learn.microsoft.com/en-us/azure/databricks/storage/default-storage)). The other choice is **your own ADLS Gen2 account**, set up as follows:
  - ☐ Create an ADLS Gen2 storage account with a hierarchical namespace, in the workspace's region.
  - ☐ Create an **Access Connector for Azure Databricks** in the storage account's region. Give its managed identity the **Storage Blob Data Contributor** role on the storage account.
  - ☐ If public network access is off on the storage account, turn on **Allow Azure trusted services**.
  - ☐ In Databricks, create a **storage credential** from the access connector and an **external location** for the container ([steps](https://learn.microsoft.com/en-us/azure/databricks/connect/unity-catalog/cloud-storage/external-locations-adls)).
  - ☐ Set each catalog's managed storage location to its own external location. The best-practices page prefers catalog-level storage as the main unit of data isolation ([best practices](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/best-practices)).
- ☐ Create one **catalog** per environment, with an admin who may create catalogs. Fluid Forge reads the catalog and never creates it.
- ☐ If the trial will land files from a DuckDB acquisition, create a **Unity Catalog volume** of its own for them, at a path of the form `/Volumes/<catalog>/<schema>/<volume>`, and let the service principal read and write files in it ([landing a DuckDB acquisition](../providers/databricks.md#landing-a-duckdb-acquisition)).

## 4. Compute and cost

- ☐ Create one small **SQL warehouse** per environment and note its **id**, which is not a secret. Start with the smallest size and raise it if statements queue. A workspace admin, or a user who may create clusters, can create one. Microsoft steers to the serverless type where your region supports it ([warehouse types](https://learn.microsoft.com/en-us/azure/databricks/compute/sql-warehouse/warehouse-types), [create one](https://learn.microsoft.com/en-us/azure/databricks/compute/sql-warehouse/create)).
- ☐ Confirm that **serverless compute** is available. Fluid Forge runs a dbt build that sets `execution.runtime.platform: databricks` as a serverless job, and Lakeflow pipelines and data quality monitoring on serverless compute. Microsoft says notebooks, jobs and pipelines need no enablement, only a Unity Catalog workspace in a supported region ([serverless compute](https://learn.microsoft.com/en-us/azure/databricks/compute/serverless/)). If you use an Azure Storage firewall, allow serverless compute through it ([serverless SQL warehouses](https://learn.microsoft.com/en-us/azure/databricks/admin/sql/serverless)).
- ☐ Create a **budget** with an email alert: account console, Usage, Budgets, Create budget ([budgets](https://learn.microsoft.com/en-us/azure/databricks/admin/account-settings/budgets)). An alert email can arrive up to 24 hours after the usage, and a budget uses list prices.

## 5. Identity

- ☐ Bring users and groups from **Microsoft Entra ID** with automatic identity management ([page](https://learn.microsoft.com/azure/databricks/admin/users-groups/automatic-identity-management/)). It is on by default for an account created after 1 August 2025. On an older account, an account admin switches it on in the account console under Security, Identity provider setup. Do not provision the same identities both ways, through it and through SCIM: the page warns of duplicates and permission conflicts.
- ☐ Create two Entra ID **groups**: one for the participants and one for the data owners.
- ☐ Add accounts for the people who will run Fluid Forge for you, as guest users in Entra ID if they are outside your tenant, and add them to the groups.
- ☐ Create a **Databricks service principal** for automation and give it an OAuth secret ([OAuth for a service principal](https://learn.microsoft.com/en-us/azure/databricks/dev-tools/auth/oauth-m2m)). An admin generates the secret in the workspace under Settings, Identity and access, Service principals. It is shown once and lasts up to two years, and a principal can hold five. A secret that goes unused for 90 days is deleted. Keep it in your secret store. **Do not send it by email or chat.**
- ☐ Give the service principal **CAN USE** on the SQL warehouse, because the secret grants no compute access by itself (same page), and `USE CATALOG` and `CREATE SCHEMA` on the catalog.
- ☐ If a contract states `metadata.owner.email` and a freshness or completeness SLO, or an `anomaly_detection` quality rule, ask an account admin to grant the service principal `USE CATALOG` on `system`, `USE SCHEMA` on `system.data_quality_monitoring` and `SELECT` on `system.data_quality_monitoring.table_results`, and check that the owner address is a user of the workspace ([emailing the owner](../providers/databricks.md#emailing-the-owner)).
- ☐ Give the two groups `USE CATALOG` on the catalog. Fluid Forge never grants it, because the catalog is not the product's.

## 6. Security

- ☐ Decide **network access**. An IP access list needs the Premium plan, its block lists are checked before its allow lists, and with Private Link it covers only public traffic ([IP access lists](https://learn.microsoft.com/en-us/azure/databricks/security/network/front-end/ip-access-list)). Private Link has its own options ([Private Link](https://learn.microsoft.com/en-us/azure/databricks/security/network/concepts/private-link)). Whichever you choose, let in the network that will run Fluid Forge, and note its address range in what you send back.
- ☐ Decide the **data export settings**, in the workspace admin settings on the Security tab: Notebook results download, Notebook exporting, SQL results download, which also covers dashboard and Genie results, and Results table clipboard features ([workspace settings](https://learn.microsoft.com/en-us/azure/databricks/admin/workspace-settings/notebooks), [AI/BI administration](https://learn.microsoft.com/en-us/azure/databricks/ai-bi/admin/)). Turn off what your policy forbids, starting with the environment that holds your own data.
- ☐ Agree that **personal data is masked before it is loaded**. Fluid Forge applies a contract's masking rules at landing only for a DuckDB acquisition, and refuses landing-time masking on an expose written another way, so mask at the source for any other load ([landing a DuckDB acquisition](../providers/databricks.md#landing-a-duckdb-acquisition)).
- ☐ Decide the scope of the **AI assistants**. Three controls apply:
  - Cross-Geo processing, from step 2.
  - **Partner-powered AI features**, on by default. An account admin controls them in the account console under Settings, Feature enablement, with an option to enforce the choice on every workspace. A workspace admin controls them under Settings, Workspace admin, Advanced ([partner-powered AI features](https://learn.microsoft.com/en-us/azure/databricks/databricks-ai/partner-powered)).
  - Who may use them. Genie One, Genie Agents and AI/BI dashboards follow the entitlements **Databricks SQL access**, to create and edit, and **Consumer access**, to view and run ([AI/BI administration](https://learn.microsoft.com/en-us/azure/databricks/ai-bi/admin/)). Genie Code is the assistant for developers ([Genie Code](https://learn.microsoft.com/en-us/azure/databricks/genie-code/)).

## 7. Later: read-only access to your source systems

Not needed for the first sandbox. When the trial moves from sample files to your live systems, prepare for each system:

- ☐ A **read-only account** limited to the tables in scope, on a read replica where one exists.
- ☐ The **network path** from where Fluid Forge runs, or from Databricks, to the system: a firewall rule or a private endpoint.
- ☐ The **refresh cadence**, and who approves access to the system.
- ☐ How the personal data in those tables is masked, at the source or when it lands.

## What to send back

| Item | Where you find it |
| --- | --- |
| Workspace URL, per environment | The workspace's page in the Azure portal |
| Azure region | The workspace's page in the Azure portal |
| Catalog name, per environment | Catalog Explorer |
| SQL warehouse id, per environment | SQL Warehouses, the warehouse, Connection details |
| Volume path, if the trial lands DuckDB acquisitions | Catalog Explorer |
| Service principal application (client) ID | Workspace settings, Identity and access, Service principals |
| Whether the service principal may create jobs and pipelines in the workspace, for contracts that run dbt jobs or Lakeflow pipelines | Your workspace admin |
| Names of the two groups | Microsoft Entra ID |
| Your decisions on cross-Geo processing, partner-powered AI features, network access and data export | Steps 2 and 6 |
| The address range that will run Fluid Forge | Whoever runs it |
| The OAuth secret | **Not by email or chat.** Put it in a secret store both teams can reach, or enter it on the machine that runs Fluid Forge. |

## What the person running Fluid Forge does with it

Set `DATABRICKS_HOST` to the workspace URL, which must start with `https://`, `DATABRICKS_CLIENT_ID` and `DATABRICKS_CLIENT_SECRET` to the service principal's OAuth pair, and `DATABRICKS_WAREHOUSE_ID` to the warehouse id. For a DuckDB acquisition, also set `DATABRICKS_STAGING_VOLUME` to the volume path. Leave `DATABRICKS_TOKEN` and `DATABRICKS_CONFIG_PROFILE` unset: a second credential beside the OAuth pair is refused. The rules are under [Credentials](../providers/databricks.md#credentials).

Then install `data-product-forge[databricks]`, and OpenTofu 1.12.0 or later (or pass `--ensure-opentofu` to `fluid apply`), and check the sign-in with `fluid doctor --contract contract.fluid.yaml --operation apply --live`, from a shell that holds those variables, because `fluid doctor` reads no project `.env` ([the Databricks identity](../cli/doctor.md#the-databricks-identity)).

## What was checked

Every Azure and Databricks statement above was read on Microsoft Learn on 15 December 2026, and the page that holds it is linked beside it. Microsoft renames features and changes defaults, so check the linked page when a step does not match your portal. The Fluid Forge statements match the [Databricks provider](../providers/databricks.md) page for CLI 0.53.0. This checklist has not been run end to end on an Azure Databricks workspace, and none of the runs listed under [How it is tested](../providers/databricks.md#how-it-is-tested) names one.
