# Windows 10/11 + VS Code setup (PowerShell)

1. Install Python 3.11 or 3.12, Git, Docker Desktop with WSL2 integration, and VS Code.
2. Open PowerShell in the extracted CloudScale repository root.
3. To avoid execution-policy issues, you can use the virtual environment's Python executable without activating it:

```powershell
Copy-Item .env.example .env
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dbt,test]"
docker compose up -d postgres
.\.venv\Scripts\cloudscale.exe generate --customers 60 --orders 320
.\.venv\Scripts\cloudscale.exe run
.\.venv\Scripts\cloudscale.exe report --tenant north_store
```

If `py -3.11` is not found, use `python -m venv .venv` with a supported Python version.

4. To verify unit tests:

```powershell
.\.venv\Scripts\python.exe -m pytest -m "not integration" -q
```

5. Open the folder in VS Code and select `.venv\Scripts\python.exe` as interpreter.
6. To stop local PostgreSQL: `docker compose down`. To delete all volumes and data **only if you intend to reset the demo**, run `docker compose down -v`.

Do not place real AWS credentials or customer information in the repository. The `.env` file is ignored by Git.
