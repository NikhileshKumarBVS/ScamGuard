# Start ScamGuard locally on port 8510 (Streamlit Cloud uses its own port, 8501)
# Run from the project folder so .streamlit/config.toml (the theme) is picked up
Set-Location $PSScriptRoot
& .\venv\Scripts\streamlit.exe run streamlit\app.py --server.port 8510
