# Backend prototype

This is **Phase 1 policy scaffolding**, not a trained detector. All `/v1/assess` input observations are supplied by the caller and never called verified AI predictions.

```bash
cd backend
python -m venv .venv
# activate your environment
pip install -r requirements.txt
pytest -q
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for Swagger UI.

Example payload:
```json
{"observations":[{"material":"plastic","confidence":0.93,"source":"user_supplied"}],"contaminated":false}
```

Next: integrate a server-side image provider, validate its outputs on a held-out waste set and label test/fixture versus real inference.
