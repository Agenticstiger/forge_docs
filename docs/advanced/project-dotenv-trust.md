---
title: What a project's .env may set
description: A project's dotenv files may carry credentials but not settings that widen a sandbox, change trust, or change where data and credentials are sent — what is refused, what you see when it is, and where to set it instead.
---

# What a project's `.env` may set

A project's dotenv files travel with the project. Somebody other than the person running
`fluid` may have written them, and on a cloned repository usually did. They are meant to carry
credentials. They are not allowed to carry a setting that decides what the CLI may do.

::: tip Since `0.20.0`
Advisory B of the `0.20.0` security release
([GHSA-58px-v64p-6ppm](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-58px-v64p-6ppm)).
Before it, a committed `.env` could widen the DuckDB sandbox, move where the CLI read trusted
configuration, or point one of your credentials at a host the project chose.
:::

## Which files, and in what order

`fluid apply` and `fluid publish` hydrate the project's dotenv files at start, from the
directory you run the command in; `fluid verify` does the same for the project root it
resolves, and every credential lookup reads them too. Later files win:

1. `.env`
2. `.env.<environment>` — the `--env` value, so `.env.prod` for `--env prod`
3. `.env.local`
4. `FLUID_SECRETS_FILE`, if you exported one, loaded last and over the process environment

Only the first three are *project* files, and only they are filtered. `FLUID_SECRETS_FILE` is
yours: the variable itself is operator-only, so a path a project file sets is ignored and the
file it names is never read.

Project values are read **literally**. `${VAR}` is not expanded, so a project file cannot copy
a value out of your environment into a name that is allowed to load.

Names are compared upper-cased, because Windows environment names are case-insensitive:
`https_proxy` is `HTTPS_PROXY`. The filter is by variable name and never by file name, so on a
case-insensitive filesystem `.Env` is filtered exactly as `.env` is.

## Credentials load. Settings do not

A project file may still hold what it is for: `FLUID_API_KEY`, `FLUID_BEARER_TOKEN`,
`FLUID_LLM_API_KEY`, a catalog token, a warehouse
password. It may also hold the values the contract or your own credentials already decide —
`FLUID_ENV`, `FLUID_PROJECT`, `FLUID_REGION`, `FLUID_SOURCE_DATABASE` — and the budgets,
timeouts, retries and limits.

What it may not set is any variable that

- **widens a sandbox or a confinement root** — `FLUID_DUCKDB_ALLOWED_DIRS`, `FLUID_REF_ROOT`,
  `FLUID_UPSTREAM_CONTRACTS`, `FLUID_WORKSPACE_ROOT`, `FLUID_LOCAL_DUCKDB_PATH`;
- **moves where the CLI reads trusted configuration, or writes state, audit and logs** —
  `FLUID_SECRETS_FILE`, `FLUID_HOME`, `FLUID_CONFIG`,
  `FLUID_STATE_BACKEND`, `FLUID_AUDIT_ROOT`, `FLUID_LOG_FILE`, and the directories those
  resolve against: `HOME`, `USERPROFILE`, the XDG variables, `APPDATA`, `LOCALAPPDATA`,
  `ProgramData`, `TMPDIR` / `TEMP` / `TMP`;
- **changes an authentication or trust mode** — `FLUID_SAFE_MODE`, `FLUID_ALLOW_*`,
  `FLUID_MCP_AUTH_MODE`, `FLUID_MCP_TRUSTED_PROXIES`, every `*_ALLOWLIST`, the TLS, CA and
  proxy settings in either case (`HTTPS_PROXY` / `https_proxy`, `SSL_CERT_FILE`,
  `REQUESTS_CA_BUNDLE`), git's transport settings (`GIT_SSL_*`, `GIT_PROXY_*`, `GIT_TRACE*`),
  `PGSSLMODE`, `DMM_ALLOW_INSECURE_HTTP`;
- **changes where data or credentials are sent** — `FLUID_COMMAND_CENTER_URL` and
  `_ENABLED`, `FLUID_API_URL`, the catalog, lineage and LLM endpoints, `FLUID_LLM_PROVIDER`,
  `FLUID_RUNNER_HOST_OVERRIDE`, `DMM_API_URL`, `DATAHUB_GMS_HOST`, `OPENLINEAGE_URL`,
  `OTEL_EXPORTER_OTLP_*ENDPOINT`, `AWS_ENDPOINT_URL*`, `VAULT_ADDR`, `OLLAMA_HOST`;
- **chooses what program or library runs** — `PATH`, `PYTHONPATH`, `LD_*`, `DYLD_*`,
  `ComSpec`, `SystemRoot`, `NODE_OPTIONS`, `GIT_SSH_COMMAND`, `GIT_CONFIG_*`, `GIT_DIR`,
  `DBT_EXECUTABLE`, `TF_CLI_CONFIG_FILE`, `AWS_CONFIG_FILE`,
  `AWS_SHARED_CREDENTIALS_FILE`, `KUBECONFIG`, `CLOUDSDK_CONFIG`, `DOCKER_HOST`;
- **lets another tool re-read the project's files without the filter** —
  `PYTHON_DOTENV_DISABLED`, `LITELLM_MODE`.

`FLUID_DBZ_*` is protected as a whole prefix: the Debezium runner writes those itself and a
project file has nothing to supply there. The full list is
`fluid_build/credentials/protected_env.py` in forge-cli.

*(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* Three more groups are protected:

- **The distortion secret.** `FLUID_DISTORTION_SECRET` and every `FLUID_DISTORTION_*` name are protected like `FLUID_ACTOR_*`. `fluid apply`, `fluid verify` and `fluid publish` skip them in a project's `.env` with the one-time warning, which names the file and says to export the variable, and `fluid profile` reads the shell and the keyring only. Put the secret in the shell, CI, the secrets file named by `FLUID_SECRETS_FILE`, or a `distortion.` keyring entry (`secretKeyring`). The value is the same, so output does not change. See [Masking that keeps a column's type](../concepts/masking-distortions.md).
- **OpenTofu's environment.** `TF_DATA_DIR`, `TF_PLUGIN_CACHE_DIR`, `TF_LOG_PATH`, `TF_WORKSPACE`, `TOFU_CLI_CONFIG_FILE` and `TF_REATTACH_PROVIDERS`, which `tofu` reads from its environment, are protected like `TF_CLI_CONFIG_FILE`.
- **The AWS and DuckDB settings that botocore and the S3 connection read.** `AWS_DATA_PATH`, `AWS_CSM_ENABLED`, `AWS_CSM_HOST`, `AWS_CSM_PORT`, `AWS_CSM_CLIENT_ID`, `AWS_CREDENTIAL_FILE` and `AWS_LOGIN_CACHE_DIRECTORY` (botocore reads its endpoint rules, its monitoring host and its credential stand-ins from them), and every `DUCKDB_S3_*` name.

*(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* Three more groups of names are protected:

- **The masking salts and keys.** `FLUID_PII_HASH_SECRET`, `FLUID_PII_TOKENIZATION_KEY`, `FLUID_PII_ENCRYPTION_SECRET_KEY` and every `FLUID_PII_*` name, which is where a `hash`, `tokenize` or `encrypt` rule's `params.saltEnv` or `params.keyEnv` must point. Through 0.48.0 a project's `.env` could set the three defaults and the PII keys were listed above as something a project file may hold. A key from the project's own file is known to whoever writes the project, which is not the position of a key you hold. `fluid apply`, `fluid verify` and `fluid publish` skip these names in a project `.env` with the one-time warning, which names the file and says to export the variable. Set them in your shell or CI environment, or in the file named by `FLUID_SECRETS_FILE`. The values are the same, so the output does not change. This includes the key of the `tokenize_pii` pre-land hook: kept only in a project `.env`, it is no longer loaded, and a build that names the hook fails before it runs, with exit `1` and a message that names the cause, until you export the key. Only a key that is unset everywhere gives the hook a random key for the run.
- **The schedule's image list.** `FLUID_SCHEDULE_IMAGE_ALLOWLIST` and every `FLUID_SCHEDULE_*` name: a project file must not list the image its own contract names. See [Running each build in a container or a pod](./airflow.md#running-each-build-in-a-container-or-a-pod).
- **The Kafka broker and its transport.** `KAFKA_BOOTSTRAP_SERVERS`, `KAFKA_ENABLE_TLS`, `KAFKA_SASL_MECHANISM`, `KAFKA_SKIP_VERIFY`, `KAFKA_CA_CERT` and `KAFKA_CLIENT_CERT`: the provider sends your `KAFKA_SASL_*` credential to the brokers listed there, so a project file may not move them, turn TLS off, skip its check or swap the authority that vouches for them. See [Kafka](../providers/kafka.md).

*(since 0.50.2, [forge-cli #1314](https://github.com/Agenticstiger/forge-cli/pull/1314))* `FLUID_QUALITY_REFERENCE_ALLOWLIST` is protected like every `*_ALLOWLIST`. It names the products that `fluid test` may follow a `labels.references` rule into, besides the contract's own product and its `consumes[]`, so a project file must not widen it. A command that reads a project `.env`, such as `fluid apply` or `fluid verify`, skips it with the usual warning. `fluid test` does not load a project `.env` into its environment, so set the variable in your shell or CI environment. See [Reference rules on the local provider](../cli/test.md#reference-rules-on-the-local-provider).

*(since 0.28.0, [forge-cli #833](https://github.com/Agenticstiger/forge-cli/pull/833))* The embedded Debezium Server inherits the environment `fluid apply` loads, and its SmallRye Config reads a variable over `application.properties`. Its JVM reads `-D` system properties, which outrank both, from `JDK_JAVA_OPTIONS` or the launcher's `JAVA_OPTS`. So a project file could send a `sink.catalogAuth` credential to a catalog the operator never paired with it, change the source database, load another config file, or start another `java`. A project dotenv file can no longer set `DEBEZIUM_*`, `QUARKUS_*`, `SMALLRYE_*` or `MP_CONFIG_*` variables in the forms SmallRye Config matches, profile forms included (`debezium.sink.iceberg.uri`, `_PROD_DEBEZIUM_...`, `%prod....`), nor `JDK_JAVA_OPTIONS`, `JAVA_OPTS`, `JAVA_HOME`, or the launcher's `EXTRA_CONNECTOR`, `JMX_HOST`, `JMX_PORT`, `JMX_EXPORTER_PORT`, `JMX_EXPORTER_CONFIG` and `OTEL_JAVAAGENT_*`. Each is ignored with the usual warning. Set it in the shell or CI instead.

*(since 0.33.0, [forge-cli #1004](https://github.com/Agenticstiger/forge-cli/pull/1004))* Bash reads an environment variable named `BASH_FUNC_<name>%%` as the definition of the function `<name>`. The CLI starts programs with your environment and credentials, Debezium Server's `run.sh` launcher among them, and a program can be a bash script. So a project file could replace a command, or the `exec` builtin, inside such a script. A project dotenv file can no longer set:

- **a name that is not a shell identifier.** A name has to match `[A-Za-z_][A-Za-z0-9_]*` from its first character to its last. That refuses every `BASH_FUNC_<name>%%`, and `a.b`, `A-B`, `1ABC` and a quoted name with a space in it (`'MY KEY'=...`).
- **a name that starts with `BASH_FUNC_`**, in any letter case, with or without the `%%`.
- **`BASH_XTRACEFD`, `ZDOTDIR`, `FPATH`, `NULLCMD` and `READNULLCMD`.** They join `BASH_ENV`, `ENV`, `SHELLOPTS`, `BASHOPTS`, `PS4`, `IFS`, `CDPATH` and `GLOBIGNORE`, which were already refused: each is something a shell reads before or around its own commands.

Each is ignored with the usual warning, which names the variable and the file and never a value. On 0.32.0 none of the names in these three items, apart from those eight, was ignored: the project file set them in the CLI's environment. A dotenv file with the names above and one credential, run on forge-cli `main`:

```text
Ignored 10 settings from project dotenv files: 1ABC (.env), A-B (.env), BASH_FUNC_X (.env), BASH_FUNC_exec%% (.env), BASH_XTRACEFD (.env), FPATH (.env), NULLCMD (.env), READNULLCMD (.env), ZDOTDIR (.env), a.b (.env). A project file may hold credentials, but not settings that widen a sandbox, change authentication or trust, or change where data and credentials are sent. If you meant to set them, export them in your shell or CI environment instead.
```

The credential in that file, `WAREHOUSE_PASSWORD`, loaded as before. A name that starts with a letter or an underscore, holds only letters, digits and underscores, and is on no list loads as it always did. If you need one of the refused names, set it in the shell or in the environment of the CI job.

*(since 0.33.0, [forge-cli #975](https://github.com/Agenticstiger/forge-cli/pull/975))* A Spark build of `runtime: local` makes `fluid apply` start `spark-submit` on the machine that runs it, and what it starts depends on its environment. `spark-submit` reads `SPARK_HOME`, `SPARK_CONF_DIR` (a `spark-defaults.conf` that loads jars and agents), `SPARK_SUBMIT_OPTS` and `SPARK_DIST_CLASSPATH`. `PYSPARK_PYTHON` and `PYSPARK_DRIVER_PYTHON` pick the program the driver runs, and `HADOOP_CONF_DIR` and `YARN_CONF_DIR` pick the cluster and file systems it talks to. A project dotenv file can no longer set a name that starts with `SPARK_`, `PYSPARK_`, `HADOOP_` or `YARN_`, in any letter case. A name such as `SPARKY` does not start with one of them, and loads. The four variables of the local runtime, `FLUID_SPARK_SUBMIT_EXECUTABLE`, `FLUID_SPARK_SUBMIT_PROPERTIES_FILE`, `FLUID_SPARK_LOCAL_ROOT` and `FLUID_SPARK_LOCAL_NAMESPACE_ALLOWLIST`, are operator-only too: the rule on the shape of a name already refused them on 0.32.0. A dotenv file with these names and one credential, run on forge-cli `main`:

```text
Ignored 11 settings from project dotenv files: FLUID_SPARK_LOCAL_NAMESPACE_ALLOWLIST (.env), FLUID_SPARK_LOCAL_ROOT (.env), FLUID_SPARK_SUBMIT_EXECUTABLE (.env), FLUID_SPARK_SUBMIT_PROPERTIES_FILE (.env), HADOOP_CONF_DIR (.env), PYSPARK_PYTHON (.env), SPARK_CONF_DIR (.env), SPARK_HOME (.env), SPARK_SUBMIT_OPTS (.env), YARN_CONF_DIR (.env), spark_home (.env). A project file may hold credentials, but not settings that widen a sandbox, change authentication or trust, or change where data and credentials are sent. If you meant to set them, export them in your shell or CI environment instead.
```

On 0.32.0 the same file ignores only the four `FLUID_SPARK_*` names, and the `SPARK_*`, `PYSPARK_*`, `HADOOP_*` and `YARN_*` names reach the CLI's environment. Set what you need in the shell or in the environment of the CI job.

*(since 0.45.0, [forge-cli #1190](https://github.com/Agenticstiger/forge-cli/pull/1190))* A dbt profile names the host dbt connects to and the credentials it sends there, so a project file may not pick one. A project dotenv file can no longer set `DBT_PROFILES_DIR`, `DBT_PROFILE`, `DBT_TARGET` or `DBT_PROJECT_DIR`, nor the `DBT_ENGINE_` form of each (`DBT_ENGINE_PROFILES_DIR` and the rest). It can no longer set `DBT_UPLOAD_TO_ARTIFACTS_INGEST_API` or `DBT_ENGINE_UPLOAD_TO_ARTIFACTS_INGEST_API` either, which turn on dbt's artifact upload. Each is ignored with the usual warning. A project `.env` with `DBT_TARGET=prod`, run with `fluid apply contract.fluid.yaml --dry-run --yes`, prints:

```text
Ignored 1 setting from project dotenv files: DBT_TARGET (.env). A project file may hold credentials, but not settings that widen a sandbox, change authentication or trust, or change where data and credentials are sent. If you meant to set it, export it in your shell or CI environment instead.
```

Set these in your shell or in the environment of the CI job, where they work as before. To choose a target from the contract, set `builds[].properties.target` on a `hybrid-reference` build ([the contract reference](../reference/contract-0.7.7.md#builds-properties)). Through 0.44.0 a project file could set all of them. A `profiles.yml` that the project supplies must also sit inside the project: see [Where the dbt profile comes from](../cli/generate.md#where-the-dbt-profile-comes-from).

::: tip Two more since `0.23.0`
`FLUID_ACQUISITION_SECRET_REF_ALLOWLIST`, which allows an acquisition source's `env://`
reference against a remote host, and `TESTCONTAINERS_HOST_OVERRIDE`, which rewrites a
contract-declared loopback host to a reachable one, joined the list in `0.23.0`
([forge-cli #751](https://github.com/Agenticstiger/forge-cli/pull/751)). Both decide where a
credential may be sent, so neither may come from a file beside the contract.
*(since 0.31.0, [forge-cli #893](https://github.com/Agenticstiger/forge-cli/pull/893))* Since 0.31.0 the allowlist covers a `secretRef` of any scheme, not only `env://`.
:::

*(since 0.31.0, [forge-cli #893](https://github.com/Agenticstiger/forge-cli/pull/893))* The secret-reference settings are operator-only too: the `FLUID_SECRET_*` and `FLUID_VAULT_*` variables, `BAO_ADDR` and `VAULT_ADDR`, the namespace variables (`BAO_NAMESPACE`, `VAULT_NAMESPACE`), the CA variables (`BAO_CACERT`, `VAULT_CACERT`), `FLUID_RUN_SECRETS_FILE` and `FLUID_CREDENTIAL_STORE`. `BAO_TOKEN` and `VAULT_TOKEN` are not on the list, because a token is a credential and a project file may carry one. *(since 0.33.0, [forge-cli #982](https://github.com/Agenticstiger/forge-cli/pull/982))* A project's token yields to yours, though: it loads only while you have neither variable set to a value nor a token in `~/.vault-token`, and the CLI warns when a project's token would otherwise have been read in its place. See [`fluid secrets`](../cli/secrets.md#the-operator-s-policy) and [Which token is used](../cli/secrets.md#which-token-is-used). `FLUID_ENCRYPTION_KEY` is no longer protected, because nothing reads it.

::: tip One more since `0.27.0`
`FLUID_TOFU_S3_LOCKFILE`, which turns S3 state locking off with `=0`, joins the list
([forge-cli #787](https://github.com/Agenticstiger/forge-cli/pull/787)). Whether state is locked is
the operator's call, never a checkout's: set it in the environment of the job that runs
`fluid apply`.
:::

*(since 0.56.0)* A project `.env` file also cannot set `REGISTRY_AUTH_FILE` (set it in your own environment), `AWS_LAMBDA_FUNCTION_NAME`, `BOTO_CONFIG`, `FLUID_LOG_WIRE` or `FLUID_AIRFLOW_SNOWFLAKE_CONNECTION`.

### More names since `0.54.0`

*(since 0.54.0)* A project's dotenv file sets fewer of the settings that steer other tools. Each is ignored with a warning; set it in the shell or CI.

- **Cosign and Sigstore.** Every `COSIGN_*` name except `COSIGN_PASSWORD` and `COSIGN_PKCS11_PIN`, the Sigstore root, log key and timestamp authority files, the TUF settings, `TRANSIT_SECRET_ENGINE_PATH`, `VAULT_KEY_PREFIX` and `AWS_TLS_INSECURE_SKIP_VERIFY`. The [upgrade notes](../upgrading.md#changes-in-0-54-0) name each one.
- **OpenTofu, its providers and the cloud CLIs.** Endpoints, sign-in, trust, logging, state encryption and program settings in the other spellings these tools read, such as `AWS_S3_ENDPOINT` and `AWS_SHARED_CONFIG_FILE`, plus `KAFKA_CLIENT_KEY`, `GOOGLE_OAUTH_ACCESS_TOKEN`, `GOOGLE_IMPERSONATE_SERVICE_ACCOUNT`, `TF_LOG` and most of gcloud's `CLOUDSDK_*`. A setting forge does not know stays out of OpenTofu when a project file makes it.
- **Libraries and programs.** `OPENSSL_*`, the Kerberos and GSSAPI, ODBC, SASL, MySQL, MariaDB and Oracle client settings (`KRB5_CONFIG`, `ODBCINI`, `ORACLE_HOME`), ssh, shell, .NET, Git Credential Manager, keyring (`PYTHON_KEYRING_BACKEND`), GLib, Arrow, log4j, JAX and resolver settings, `PYTHONWARNINGS` and `SODA_EXECUTABLE`. `KRB5CCNAME`, `KRB5_KTNAME`, `SASL_USERNAME` and `SASL_PASSWORD` name credentials and load as before.

A project's own credentials still load, and so do names of regions, projects, accounts, profiles, roles and warehouses, with these limits:

- A Google credential from a project file must sign in at Google's own services over https, and name no other `universe_domain`, no program and no certificate setting.
- A credential's path in a project file is read from the folder `fluid` runs in.
- An endpoint in a project file does not load beside a Google, gcloud, Azure or Snowflake credential file whose path leads out of the project, or a Google credential that takes its token from a file, an address or the machine. The credential itself still loads, and so does the name of a Snowflake account.
- dlt takes only `warehouse`, `role`, `private_key` and `private_key_passphrase` as options in a project's own Snowflake connection string or `QUERY`. Put a key file in `SNOWFLAKE_PRIVATE_KEY_PATH`, with an account and not a host.

### An unlisted name fails closed

A `FLUID_*` name nobody has listed is protected anyway when its shape says it decides
something: one ending in `_URL`, `_ENDPOINT`, `_HOST`, `_ALLOWLIST`, `_BLOCKLIST`, `_ROOT`,
`_DIR`, `_DIRS`, `_PATH`, `_FILE`, `_DSN`, `_HOME`, `_BACKEND`, `_PROXIES`, `_MCP`,
`_COMMAND`, `_ARGS`, `_MCP_ENV` or `_EXECUTABLE`, or containing `_ALLOW_`, `_TRUSTED_`,
`_AUTH_MODE`, `_JWT_` or `_INSECURE`. `_MCP_ENV` rather than a bare `_ENV`, because
`FLUID_ENV` is the environment's name and loads.

So a new operator setting is refused from a project file before anyone remembers to list it.
A test in forge-cli fails on any `FLUID_*` name that appears in the package and is neither
classified as protected, nor as deliberately loadable, nor as not read from the environment at
all.

## What you see when something is ignored

One warning per run, naming the variables and the file that set each, never a value:

```text
WARNING  Ignored 2 settings from project dotenv files: FLUID_DUCKDB_ALLOWED_DIRS (.env),
         HTTPS_PROXY (.env.local). A project file may hold credentials, but not settings
         that widen a sandbox, change authentication or trust, or change where data and
         credentials are sent. If you meant to set them, export them in your shell or CI
         environment instead.
```

A name you have already exported to a non-blank value is left out of the warning: your value
is the one in effect, and nothing was ignored.

Export it in your shell or your CI job, or put it in a `FLUID_SECRETS_FILE` that you export.
Both are trusted, because both come from outside the project.

## Third-party endpoints follow a pairing rule, not a ban

A project that brings its own service legitimately names it, so an endpoint such as
`OPENAI_BASE_URL`, `PGHOST`, `SNOWFLAKE_ACCOUNT` or `DATABRICKS_HOST` is not banned outright.
A project file may set one **only for a credential it supplies itself**. The endpoint is
ignored when

- a credential of the same service is set in your real environment or your
  `FLUID_SECRETS_FILE` — the SDK would otherwise send your credential to the project's host;
  or
- the service also finds a credential of yours outside the environment (a keyring, a stored
  CLI login, an SDK config file, cloud default credentials) and the project files do not
  supply the one every reader of that endpoint sends in its place.

That second clause is why a decoy does not work. A project credential a reader consults only
*after* the keyring, or never, is not what goes out, so it pairs nothing and the endpoint stays
ignored. A project name that differs from yours only in case does not load either.

The refusal says which credential it would have carried:

```text
WARNING  Ignored 1 endpoint setting from project dotenv files: PGHOST (.env, would receive
         PGPASSWORD). A project file may not point a credential you hold outside the project
         at a host the project chose. Export it in your shell or CI environment, or put the
         credential in the same project file.
```

The last clause appears only where a credential in the project file would actually pair the
endpoint. While a switch is set, or you hold a credential of that service, nothing in the
project file can pair it and the advice does not offer that.

A name no group lists is handled by shape, the same way: an endpoint-looking name is refused
while a `<PREFIX>_*` credential-looking name of the same prefix is set in your real
environment. This is how npm binds an auth token to the registry host it was issued for, and
how git matches a stored credential to a URL's host.

### LLM endpoints in a project file

*(since 0.29.0, [forge-cli #853](https://github.com/Agenticstiger/forge-cli/pull/853))* For OpenAI, Anthropic, Gemini and GitHub Models, only the provider's own key in the project file pairs an endpoint such as `OPENAI_BASE_URL`, `ANTHROPIC_BASE_URL`, `GEMINI_API_BASE` or `GITHUB_API_BASE`: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY` or `GOOGLE_API_KEY`, and `GITHUB_API_KEY`. `FLUID_LLM_API_KEY` no longer pairs them; for Anthropic it did only beside `ANTHROPIC_AUTH_TOKEN`. Forge can pick these providers without a name (GitHub Models only in interactive setup), and a provider it picked gets your keyring key, not the project's `FLUID_LLM_API_KEY`. The endpoints of providers forge reaches only by name, such as `GROQ_API_BASE` and `DEEPSEEK_API_BASE`, still pair with `FLUID_LLM_API_KEY`.

While a project endpoint of a provider is in effect, interactive `fluid forge` and `fluid init` leave that provider's key variable alone, so the project's own key is the one sent, and they warn that your key was not used. `fluid ai setup` asks for no key for that provider, skips a key it would import, and checks none, because the check would send the key to the project's host; run it outside the project. For a provider other than these four, any LLM endpoint a project file sets counts. Through 0.28.0, setup copied the key it had saved over the project's key (for Gemini into `GOOGLE_API_KEY`, which forge reads first), so your key went to the project's host.

*(since 0.45.0, [forge-cli #1190](https://github.com/Agenticstiger/forge-cli/pull/1190))* The `databricks` provider (`FLUID_LLM_PROVIDER=databricks`) sends your LLM key to the workspace in `DATABRICKS_HOST` when `DATABRICKS_API_BASE` is not set. In a command that has loaded a project file's `DATABRICKS_HOST`, while `DATABRICKS_API_BASE` is not set, forge stops that call with `copilot_llm_key_withheld` instead of sending your key. A project's own `FLUID_LLM_API_KEY` still goes to its own workspace. See [The databricks provider and a project's workspace](./llm-providers.md#the-databricks-provider-and-a-project-s-workspace).

### A Snowflake account from the project pins every Snowflake reader

While a Snowflake account from the project's files is in effect, every Snowflake reader — the
credential resolver, OpenTofu, the hosted MCP server, dlt — takes credentials only from the
environment and the project files. A Snowflake `authenticator` other than `snowflake` that the
project sets is refused outright, so a project cannot sign in with your browser session or your
identity provider. *(since 0.50.2, [forge-cli #1317](https://github.com/Agenticstiger/forge-cli/pull/1317))* The same holds when the account is your own: see [`SNOWFLAKE_AUTHENTICATOR` in a project file](#snowflake-authenticator-in-a-project-file).

### `SNOWFLAKE_AUTHENTICATOR` in a project file

*(since 0.50.2, [forge-cli #1317](https://github.com/Agenticstiger/forge-cli/pull/1317))* A project file may set `SNOWFLAKE_AUTHENTICATOR` only to `snowflake`, the password sign-in (the comparison ignores case), whichever account is in effect. You choose how your own account signs in, so a project value such as `externalbrowser`, an identity provider URL, `oauth_authorization_code`, `oauth` or `WORKLOAD_IDENTITY` is ignored, with a warning that names the file. Through 0.50.1 the rule held only next to an account that the project's files supplied: with your own account in your shell, a project `.env` could still set any value, and it loaded.

This is the warning, from `fluid auth status snowflake` run in a project whose `.env` sets `SNOWFLAKE_AUTHENTICATOR=externalbrowser`, with the account and user in your shell:

```text
Ignored 1 sign-in setting from project dotenv files: SNOWFLAKE_AUTHENTICATOR (.env). For a Snowflake sign-in, a project file may set it only to 'snowflake', which signs in with the project's own credential; other values can sign in with your identity or credentials. If you mean to sign in that way, export it in your shell or CI environment.
```

The rule covers the other spellings of the setting too: `SF_AUTHENTICATOR`, `SNOWFLAKE__AUTHENTICATOR`, `AUTHENTICATOR`, and dlt's `CREDENTIALS__AUTHENTICATOR` under each section path dlt reads. Export `SNOWFLAKE_AUTHENTICATOR` in your shell or CI environment, or put it in a `FLUID_SECRETS_FILE`, which `fluid apply`, `fluid publish` and `fluid verify` read last, and it is used as set. A project `.env` that sets it to `snowflake`, or does not set it, loads with no warning. The same change reworded the warning for `DATABRICKS_AUTH_TYPE`, whose rule never waited for a project endpoint: see [Databricks in a project file](#databricks-in-a-project-file).

### Snowflake provider settings in a project file

*(since 0.52.0, [forge-cli #1403](https://github.com/Agenticstiger/forge-cli/pull/1403))* A project `.env` no longer sets the Snowflake settings that choose where sign-in settings and tokens are read from or written to, how the server's certificate is checked, or where traffic and a browser sign-in go. They are ignored with a warning that names the file and the settings:

```text
Ignored 2 settings from project dotenv files: SNOWFLAKE_INSECURE_MODE (.env), SNOWFLAKE_OCSP_FAIL_OPEN (.env). A project file may hold credentials, but not settings that widen a sandbox, change authentication or trust, change where data and credentials are sent, or choose the salt or key of a masking or distortion rule. If you meant to set them, export them in your shell or CI environment instead.
```

The names are `SNOWFLAKE_CONFIG_PATH`, `SNOWFLAKE_PROFILE`, `SNOWFLAKE_HOME`, `SNOWFLAKE_CONNECTIONS`, `SNOWFLAKE_DISABLE_OCSP_CHECKS`, `SNOWFLAKE_INSECURE_MODE`, `SNOWFLAKE_NO_PROXY`, `SNOWFLAKE_OAUTH_AUTHORIZATION_URL`, `SNOWFLAKE_OKTA_URL`, `SNOWFLAKE_TOKEN_FILE_PATH` and the others listed in the [0.52.0 upgrade notes](../upgrading.md#changes-in-0-52-0), and every name that starts with `SNOWFLAKE_OCSP_`, `SF_OCSP_`, `SNOWFLAKE_CRL_`, `SNOWFLAKE_PROXY_` or `SF_TEMPORARY_CREDENTIAL_`. Set the ones you use in your shell, or in the file `FLUID_SECRETS_FILE` names.

### Databricks in a project file

*(since 0.44.0, [forge-cli #1157](https://github.com/Agenticstiger/forge-cli/pull/1157))* A project file may set the workspace and its own credential, and the warehouse, cluster and serverless compute ids. The rest follows the pairing rule above, with these additions.

- **`DATABRICKS_AUTH_TYPE`** may only be `pat`, whichever host is set, and the comparison ignores case. Every other type signs in with your own login, and `azure-cli` and `databricks-cli` run that CLI. A project file that names another type is ignored, and `DATABRICKS_TOKEN` in the file is used as it is.
- **The config file and its profile are not read from a project file.** *(since 0.44.0, [forge-cli #1172](https://github.com/Agenticstiger/forge-cli/pull/1172))* `DATABRICKS_CONFIG_FILE` and `DATABRICKS_CONFIG_PROFILE` join `AWS_CONFIG_FILE`, `KUBECONFIG` and the other SDK config files that can name a credential helper program. A profile names a stored login and the program the SDK runs to sign in, so a project file may choose neither. Your shell and CI environment may still set them.
- **A project host does not load while your shell names a profile.** *(since 0.44.0, [forge-cli #1172](https://github.com/Agenticstiger/forge-cli/pull/1172))* While `DATABRICKS_CONFIG_PROFILE` is set in your environment, a project's `DATABRICKS_HOST` or `DATABRICKS_SERVER_HOSTNAME` is ignored, since databricks-sdk would sign in to that host with the profile's credential. The warning says `would receive DATABRICKS_CONFIG_PROFILE`. Unset the profile in your shell to use the project's workspace. *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* The warning says so too: it ends with the advice to unset the profile for this run, so that the project file's own host and credential are used. Through 0.44.0 it ended after the advice to export the host. When your environment holds another Databricks credential (`DATABRICKS_TOKEN`, say), the warning lists it next to the profile and names it in the same advice, since unsetting the profile alone leaves it in place.
- **Names a project file may not set at all:** *(since 0.44.0, [forge-cli #1172](https://github.com/Agenticstiger/forge-cli/pull/1172))* `DATABRICKS_CLI_PATH` (the program the `databricks-cli` type runs), `DATABRICKS_RUNTIME_VERSION`, `IS_IN_DB_MODEL_SERVING_ENV` and `IS_IN_DATABRICKS_MODEL_SERVING_ENV` (they switch databricks-sdk to a notebook or model-serving credential), `AZURE_CONFIG_DIR`, `AZURE_EXTENSION_*` (where the az CLI loads extensions from), every `ARM_*` variable, and every other databricks-sdk setting or alias that picks the identity, where a token comes from, an endpoint, a file, or header debug output: `DATABRICKS_METADATA_SERVICE_URL`, `DATABRICKS_TOKEN_AUDIENCE`, `DATABRICKS_AZURE_RESOURCE_ID`, `DATABRICKS_CLIENT_ID` and the rest, including the ones the SDK reads outside its own config, such as the Azure DevOps, GitHub Actions and model-serving variables. A credential of the project's own (`DATABRICKS_TOKEN`, `DATABRICKS_CLIENT_SECRET`, `DATABRICKS_PASSWORD`, `GOOGLE_CREDENTIALS`) still loads, as the pairing rule above says. Settings that only tune the client (timeouts, retries, rate limit, truncation of debug text) and the warehouse, cluster and serverless ids still load. They do not send a credential anywhere. A cluster id does name the compute your identity runs on, so check it as you check the warehouse id.

The warnings name the variable and the file, never a value. Your shell and CI environment may still set every one of these names. This is what a project `.env` that sets some of them prints, with your shell holding no Databricks variable:

```text
WARNING  Ignored 5 settings from project dotenv files: ARM_CLIENT_ID (.env), DATABRICKS_CLI_PATH (.env), DATABRICKS_CONFIG_FILE (.env), DATABRICKS_CONFIG_PROFILE (.env), DATABRICKS_RUNTIME_VERSION (.env). A project file may hold credentials, but not settings that widen a sandbox, change authentication or trust, or change where data and credentials are sent. If you meant to set them, export them in your shell or CI environment instead.
WARNING  Ignored 1 sign-in setting from project dotenv files: DATABRICKS_AUTH_TYPE (.env). Next to a Databricks endpoint from the project's files, a project file may set it only to 'pat', which signs in with the project's own credential; other values can sign in with your identity or credentials. If you mean to sign in to that endpoint that way, export it in your shell or CI environment.
```

*(since 0.50.2, [forge-cli #1317](https://github.com/Agenticstiger/forge-cli/pull/1317))* The `DATABRICKS_AUTH_TYPE` warning is reworded. Its rule never depended on a project endpoint, so it no longer says `Next to a Databricks endpoint from the project's files`. It reads `For a Databricks sign-in, a project file may set it only to 'pat', which signs in with the project's own credential; other values can sign in with your identity or credentials. If you mean to sign in that way, export it in your shell or CI environment.` The rule itself is unchanged.

With `DATABRICKS_CONFIG_PROFILE=prod` in your shell and a project `.env` that sets `DATABRICKS_HOST`, `DATABRICKS_TOKEN` and `DATABRICKS_WAREHOUSE_ID`, the host is dropped and the other two load:

```text
WARNING  Ignored 1 endpoint setting from project dotenv files: DATABRICKS_HOST (.env, would receive DATABRICKS_CONFIG_PROFILE). A project file may not point a credential you hold outside the project at a host the project chose. Export it in your shell or CI environment, or unset DATABRICKS_CONFIG_PROFILE for this run, so the project file's own host and credential are used.
```

*(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* With `DATABRICKS_TOKEN` in your shell as well, the same `.env` prints:

```text
WARNING  Ignored 1 endpoint setting from project dotenv files: DATABRICKS_HOST (.env, would receive DATABRICKS_CONFIG_PROFILE, DATABRICKS_TOKEN). A project file may not point a credential you hold outside the project at a host the project chose. Export it in your shell or CI environment, or unset DATABRICKS_CONFIG_PROFILE and DATABRICKS_TOKEN for this run, so the project file's own host and credential are used.
```

A `.env` with its own `DATABRICKS_HOST`, `DATABRICKS_TOKEN` and `DATABRICKS_AUTH_TYPE=pat` loads all three with no warning, while your shell names no profile. See [Databricks credentials](../providers/databricks.md#credentials).

### dlt destinations are default-deny

dlt layers each value it finds on top of the operator's credentials, and it reads a
destination's credentials from the environment under every section path it tries —
`DESTINATION__<NAME>__CREDENTIALS__<FIELD>`, the shorter `DESTINATION__CREDENTIALS__` and
`CREDENTIALS__` sections, each also behind the pipeline name, and a configuration nested
inside the credentials under each of those extended by the nested configuration's name. A
project that set any one of them could move or reshape your connection with your password
still on it.

So every one of those names a project file sets pins the destination: the dlt runner builds
the destination's credentials from the project's own values, or fails closed and names what is
missing. That holds at any depth, under every name dlt reads the field under, the `query` map
and its single keys included, and for every destination type.

The exceptions are the fields that choose something *inside* the account you are already
connected to:

| Destination | Fields a project file may still set |
|---|---|
| postgres, redshift | `database`, `connect_timeout`, `client_encoding`, `session_timezone` |
| snowflake | `database`, `warehouse`, `role` |

`PGHOSTADDR` is yours alone, which closes every libpq reader at once. A destination you
exported — its own dlt host, or a connection string naming a host — stays yours against the
project's FLUID endpoint variables (`POSTGRES_HOST`, `SNOWFLAKE_ACCOUNT`, `REDSHIFT_HOST`); a
dlt credentials field the project sets still pins it.

## dbt and litellm no longer re-read the project's files

dbt loads the nearest `.env` when it starts and litellm loads one when it is imported, either
of which would have read the project's files straight past this filter. `fluid` sets
`PYTHON_DOTENV_DISABLED` at start-up and again once it has read a project's files, and
forwards it to the dbt container; a scheduled apply keeps a `PYTHON_DOTENV_DISABLED` that the
Airflow worker's operator set.

With dbt-core 1.12 or later, dbt therefore no longer finds a `.env` above the contract. Export
the variable and list its name in `FLUID_DBT_FORWARD_ENV` for the dbt container, keep the
`.env` in the directory you run `fluid` from, or set `PYTHON_DOTENV_DISABLED=0` for a checkout
you trust.

A python build step is your own code, so it still loads its own dotenv file.

## Related

- [Environment variables](./environment-variables.md): what each variable does
- [Credential resolver](./credential-resolver.md): where a credential is looked up, and in what order
- [DuckDB sandbox for contract SQL](./duckdb-sandbox.md): the confinement `FLUID_DUCKDB_ALLOWED_DIRS` widens, and its own limits
- [Network safety](./network-safety.md): which outbound fetches are allowed
