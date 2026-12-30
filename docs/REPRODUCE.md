# Reproduce RetailLens on Windows

Use a local, unsynced working folder and an NTFS volume with space for the archive, PostgreSQL and a second disposable cluster. Run commands at the Git repository root in an Anaconda PowerShell prompt. The scripts target a per-user Anaconda installation at `$HOME\anaconda3`, PostgreSQL 19 at `C:\Program Files\PostgreSQL\19`, port 5432 and 64-bit Power BI Desktop with project support. Check the executable paths in the PowerShell wrappers if your installation differs. Git for Windows is required for the exclusion test.

## 1. Environment and input

```powershell
conda env create -f environment.yml
conda activate retaillens
python -m pytest -q
$base = Join-Path $env:LOCALAPPDATA 'RetailLens'
'raw','interim','processed' | ForEach-Object {
    New-Item -ItemType Directory -Force -Path (Join-Path $base "data\$_")
}
```

For an existing environment start with activation. Choose The Complete Journey on the [official download page](https://www.dunnhumby.com/source-files/), review the current terms, complete the form and use the publisher's delivery instructions. Store the unchanged ZIP under `%LOCALAPPDATA%\RetailLens\data\raw`. Check its name and SHA-256 against the [edition manifest](dataset_manifest.json). Stop on a mismatch. Never edit the expected digest to force a pass.

```powershell
python src/profile_raw.py
python src/profile_raw.py --profile
python src/coverage_scan.py
```

These write private results under `data\interim`. Check the local inventory and guide before profiling. The local research checkout includes an independent control fixture. In the source-only checkout, create that fixture from the pinned ZIP on your private machine. This command runs the high-precision CSV calculation independently of SQL. The fixture is ignored by Git.

```powershell
if (!(Test-Path -LiteralPath tests/source_totals.json)) {
    $controls = python src/source_controls.py
    if ($LASTEXITCODE) { throw 'Source verification failed' }
    $controls | Set-Content -Encoding Ascii -LiteralPath tests/source_totals.json
}
```

## 2. Database and credentials

Use an isolated local PostgreSQL service. The first command is for an empty installation only. It creates the database, schemas and reporting login. The first prompt is for the local administrator. Choose separate new passwords for the reporting and loading roles. Enter them at the interactive prompts only. The wrappers store per-user Windows DPAPI files outside the repository and restore the process environment after use.

```powershell
& 'C:\Program Files\PostgreSQL\19\bin\psql.exe' -X -W -h 127.0.0.1 -p 5432 -U postgres -d postgres -f sql/bootstrap.sql
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\src\verify_db.ps1 -Save
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\src\loader.ps1 -Setup
```

Skip all three setup commands when the roles and credentials already exist. Use `-Save` on the appropriate wrapper to replace a stored credential. Keep the two roles distinct. The reporting connection reads analytics and has no raw transaction access under the loaded model.

## 3. Ingestion and reporting

Stop at any error. The loader checks the source and model signatures. It loads within a transaction and verifies the committed batch again. A matching existing database is checked without appending another copy. Resolve a partial setup or signature mismatch before proceeding.

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\src\verify_db.ps1
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\src\loader.ps1 -Run
foreach ($phase in 'verify','3','4','5','6','7','reach') {
    powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\src\report.ps1 -Phase $phase
    if ($LASTEXITCODE) { throw "Failed phase $phase" }
}
```

The reporting stages produce commercial summaries, event histories, campaign comparisons, product screens and model imports in order. Preserve any previous outputs separately before regenerating. Each stage verifies upstream fingerprints. The last step independently checks buyer unions and repeat counts from the purchase view.

## 4. Model, report and tests

```powershell
python src/bi_project.py
python -m pytest -q
python tests/postgres_integration.py
python src/bi_project.py --private
```

The integration test provisions a disposable PostgreSQL cluster on a free loopback port. It needs the qualified ZIP and control fixture. The private build refuses to overwrite an existing BI9 folder. Open `%LOCALAPPDATA%\RetailLens\BI9\RetailLens.pbip`. Refresh the imported tables, wait for completion, save locally, close and reopen before validating. The data-free definitions in the repository use a placeholder. Keep them free of imported data.

For schema validation use an environment with `jsonschema`, `referencing` and `requests`. The validator fetches Microsoft schemas on first use and caches them privately.

```powershell
python -m pip install jsonschema referencing requests
python src/validate_pbir.py
```

The private research checkout also has edition-specific checks. When present, run `python tests/verify_private.py`, `python tests/verify_batch.py` and `python tests/verify_quality.py`. For live DAX checks, identify the intended process with `Get-Process PBIDesktop | Select-Object Id,MainWindowTitle,StartTime` and pass its numeric ID to `powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\src\test_desktop.ps1 -DesktopId <id>`. Keep captured evidence private. The source-only copy omits these result-bearing checks and the financial fixture. See [sharing boundaries](SHARING.md).
