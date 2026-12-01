import requests

KEYS = {
    "testing": "b712a366a89c432985fabfdc86e661b4",
    "master": "4ee8803be83b43efb3361fd4202dd287",   # copy it with the copy icon
}
HOSTS = ["https://api.zerobounce.net", "https://api-us.zerobounce.net", "https://api-eu.zerobounce.net"]

for name, key in KEYS.items():
    key = key.strip()
    for host in HOSTS:
        c = requests.get(f"{host}/v2/getcredits", params={"api_key": key}, timeout=30)
        v = requests.get(f"{host}/v2/validate",
                         params={"api_key": key, "email": "hari@vrtj0.onmicrosoft.com"}, timeout=30)
        print(f"{name} | {host}")
        print("  credits :", c.text)
        print("  validate:", v.text[:150])