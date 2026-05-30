# Unit Test Plan — US_037: Local Data Storage & Network Isolation Enforcement

## Metadata
- **User Story**: us_037
- **Epic**: EP-009 — Privacy & Data Security
- **Test File**: `backend/tests/test_data_locality.py`
- **Framework**: pytest 8.3.0, pytest-asyncio 0.24.0, httpx ASGITransport
- **UI Impact**: No — backend/infrastructure only

---

## Test Coverage Matrix

| TC | Description | AC | File Under Test |
|----|------------|-----|-----------------|
| TC-037-001 | Valid internal DATABASE_URL accepted (no regression) | AC-4 | config.py |
| TC-037-002 | `amazonaws.com` DATABASE_URL raises ValidationError | AC-4 | config.py |
| TC-037-003 | `azure.com` DATABASE_URL raises ValidationError | AC-4 | config.py |
| TC-037-004 | `supabase.io` DATABASE_URL raises ValidationError | AC-4 | config.py |
| TC-037-005 | `neon.tech` DATABASE_URL raises ValidationError | AC-4 | config.py |
| TC-037-006 | Cloud host match is case-insensitive | AC-4 | config.py |
| TC-037-007 | startup_event raises RuntimeError on cloud DATABASE_URL | AC-6 | main.py |
| TC-037-008 | startup_event completes with internal DATABASE_URL | AC-6 | main.py |
| TC-037-009 | RuntimeError message matches spec exactly | AC-6 | main.py |
| TC-037-010 | `image_extractor.py` contains no cloud SDK imports | AC-1 | image_extractor.py |
| TC-037-011 | postgres service in docker-compose.yml has no `ports:` | AC-2 | docker-compose.yml |
| TC-037-012 | `sqlite_path` default is a local file path | AC-5 | config.py |
| TC-037-013 | `_REMOTE_DB_HOSTS` exports all required hostnames | AC-4/AC-6 | config.py |

---

## Test Design Notes

### config.py tests (TC-037-001 through TC-037-006, TC-037-012, TC-037-013)
- Use `monkeypatch.setenv` + direct `Settings()` instantiation (bypass `get_settings` lru_cache)
- Call `get_settings.cache_clear()` before and after each test to avoid cache poisoning
- Cloud-host tests expect `pydantic.ValidationError` (validator runs at model init time)

### main.py startup test (TC-037-007, TC-037-008, TC-037-009)
- Test `startup_event()` directly by calling it as a coroutine with `anyio.from_thread.run_sync` pattern — or simpler: use `pytest.mark.asyncio` and `await startup_event()` after setting env
- Patch `config.get_settings` to return a `MagicMock(database_url=...)` to avoid full Settings instantiation in startup tests
- TC-037-007: `database_url` contains `amazonaws.com` → `RuntimeError` raised
- TC-037-008: `database_url` is internal → no exception, `os.makedirs` called

### Static analysis / file-content tests (TC-037-010, TC-037-011)
- TC-037-010: Read `image_extractor.py` source text, assert none of the forbidden strings (`boto3`, `azure-storage-blob`, `google-cloud-storage`, `httpx.put`, `requests.put`) appear
- TC-037-011: Read `docker-compose.yml` source text; parse the postgres service block and assert no `ports:` key exists under it (or assert `ports:` does not appear in the postgres service YAML node). Use `yaml.safe_load` for reliable parsing.

---

## Fixtures Required
- `monkeypatch` (built-in pytest)
- `tmp_path` — not needed (no file creation)
- `_clear_cache()` helper (already in test_config.py pattern, redefined locally)
