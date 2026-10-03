import sys
sys.path.insert(0, '/home/trading_ceo/projects/python-trader')
from orbiter.core.broker import create_broker_client
from datetime import datetime, timedelta
import pytz

# Create broker client
broker = create_broker_client('upstox', segment='mcx')

# Try to get history for ALUMINI token
ist = pytz.timezone('Asia/Kolkata')
end_dt = datetime.now(ist)
start_dt = end_dt - timedelta(minutes=120)

print("Testing get_time_price_series:")
print(f"  exchange: MCX")
print(f"  token: 487655")
print(f"  start: {start_dt.timestamp()}")
print(f"  end: {end_dt.timestamp()}")
print(f"  interval: 5")

res = broker.api.get_time_price_series(
    exchange='MCX',
    token='487655',
    starttime=start_dt.timestamp(),
    endtime=end_dt.timestamp(),
    interval=5
)

print(f"\nResult: {res}")
print(f"Type: {type(res)}")
if isinstance(res, list):
    print(f"Length: {len(res)}")
