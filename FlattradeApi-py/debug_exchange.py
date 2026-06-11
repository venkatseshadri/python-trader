import socket
import requests
import hashlib

# aggressive force ipv4
original_getaddrinfo = socket.getaddrinfo
def patched_getaddrinfo(*args):
    responses = original_getaddrinfo(*args)
    return [res for res in responses if res[0] == socket.AF_INET]
socket.getaddrinfo = patched_getaddrinfo

# CONFIG
API_KEY = "37d30474def84eb1a0666f1dc2bc0e4f"
API_SECRET = "YOUR_API_SECRET_HERE" # <--- MAKE SURE THIS IS CORRECT
AUTH_CODE = "bf96d565-693f-4f38-beb9-be832a6d98ee" # From your latest log

# SHA256(API_KEY + CODE + API_SECRET)
hash_input = f"{API_KEY}{AUTH_CODE}{API_SECRET}"
api_checksum = hashlib.sha256(hash_input.encode()).hexdigest()

url = "https://authapi.flattrade.in/trade/apitoken"
payload = {
    "api_key": API_KEY,
    "request_code": AUTH_CODE,
    "api_secret": api_checksum
}

print(f"Testing exchange with IP: 187.77.188.100")
try:
    response = requests.post(url, json=payload, timeout=10)
    print(f"Status: {response.status_code}")
    print(f"Body: {response.text}")
except Exception as e:
    print(f"Connection Error: {e}")
