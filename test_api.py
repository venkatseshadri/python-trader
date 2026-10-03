import requests
import json

# Load credentials
creds = json.load(open('/home/trading_ceo/projects/python-trader/config/creds.json'))
api_key = creds.get('upstox', {}).get('api_key')
access_token = creds.get('upstox', {}).get('access_token')

# Get MCX instruments first
headers = {
    'Authorization': f'Bearer {access_token}',
    'Content-Type': 'application/json'
}

# Try to get instruments for MCX
url = 'https://api.upstox.com/v2/market/instrument/quoted'
params = {
    'exchange': 'MCX',
    'symbol': 'ALUMINI'
}
resp = requests.get(url, headers=headers, params=params)
print(f"Instruments response: {resp.status_code}")
print(resp.text[:500])
