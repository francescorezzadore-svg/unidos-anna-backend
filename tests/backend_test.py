import os, time, requests, pytest

BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL', 'https://united-for-anna.preview.emergentagent.com').rstrip('/')

def test_root():
    r = requests.get(f"{BASE}/api/", timeout=15)
    assert r.status_code == 200
    assert "Unidos" in r.json().get("message", "")

def test_exchange_rate_first_call():
    # Force cache reset by hitting an alt pair first won't matter since key-based; just test fields
    r = requests.get(f"{BASE}/api/exchange-rate?base=EUR&target=USD", timeout=20)
    assert r.status_code == 200, r.text
    d = r.json()
    for k in ["base","target","rate","last_updated_unix","cached"]:
        assert k in d
    assert d["base"] == "EUR" and d["target"] == "USD"
    assert isinstance(d["rate"], float) and d["rate"] > 0
    assert isinstance(d["last_updated_unix"], int) and d["last_updated_unix"] > 0

def test_exchange_rate_cached_second_call():
    requests.get(f"{BASE}/api/exchange-rate?base=EUR&target=USD", timeout=20)
    time.sleep(1)
    r = requests.get(f"{BASE}/api/exchange-rate?base=EUR&target=USD", timeout=20)
    assert r.status_code == 200
    assert r.json().get("cached") is True

def test_campaign():
    r = requests.get(f"{BASE}/api/campaign", timeout=15)
    assert r.status_code == 200
    d = r.json()
    assert d["donation_url"] == "https://unidosxanna.donando.cl/causa/UnidosporAnna-5890"
    assert d["platform"] == "Donando"
