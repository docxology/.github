# Testing

CI runs `python -m pytest -q` on Python 3.12 using `.github/workflows/ci.yml`.

Run the local test checks with:

```bash
python -m pip install pytest pyyaml
python -m pytest -q
```

Keep tests deterministic, offline, and based on real files or crafted temporary fixtures.
