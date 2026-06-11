from NorenRestApiPy.NorenApi import NorenApi
from threading import Timer
import pandas as pd
import time
import concurrent.futures
import os
import yaml

from broker_config import get_broker_config, BROKER_ENDPOINTS, is_simulation_mode

api = None

class Order:
    def __init__(self, buy_or_sell=None, product_type=None,
                 exchange=None, tradingsymbol=None,
                 price_type=None, quantity=None,
                 price=None, trigger_price=None, discloseqty=0,
                 retention="DAY", remarks="tag",
                 order_id=None):
        self.buy_or_sell = buy_or_sell
        self.product_type = product_type
        self.exchange = exchange
        self.tradingsymbol = tradingsymbol
        self.quantity = quantity
        self.discloseqty = discloseqty
        self.price_type = price_type
        self.price = price
        self.trigger_price = trigger_price
        self.retention = retention
        self.remarks = remarks
        self.order_id = None

def get_time(time_string):
    data = time.strptime(time_string, "%d-%m-%Y %H:%M:%S")
    return time.mktime(data)

class ShoonyaApiPy(NorenApi):
    def __init__(self, broker=None, cred_file=None):
        if not broker and cred_file:
            broker = self._get_broker_from_creds(cred_file)
        if not broker:
            broker = "shoonya"
        
        config = get_broker_config(broker)
        
        if is_simulation_mode(broker):
            self.broker = broker
            self.broker_name = config["name"]
            self.is_simulation = True
            self.host = None
            self.ws_url = None
            print(f"Running in SIMULATION mode ({self.broker_name})")
        else:
            self.broker = broker
            self.broker_name = config["name"]
            self.is_simulation = False
            self.host = config["rest"]
            self.ws_url = config["websocket"]
            NorenApi.__init__(self, host=self.host, websocket=self.ws_url)
            print(f"Connected to {self.broker_name} ({self.host})")
        
        global api
        api = self

    def _get_broker_from_creds(self, cred_file):
        if not os.path.exists(cred_file):
            return None
        try:
            with open(cred_file, "r") as f:
                creds = yaml.safe_load(f)
                return creds.get("broker", "shoonya").lower()
        except:
            return None

    def place_basket(self, orders):
        if self.is_simulation:
            return self._simulate_basket(orders)
        resp_err = 0
        resp_ok = 0
        result = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            future_to_url = {executor.submit(self.place_order, order): order for order in orders}
            for future in concurrent.futures.as_completed(future_to_url):
                url = future_to_url[future]
                try:
                    result.append(future.result())
                    resp_ok += 1
                except Exception as exc:
                    print(exc)
                    resp_err += 1
        return result

    def placeOrder(self, order):
        if self.is_simulation:
            return self._simulate_order(order)
        return NorenApi.place_order(self, buy_or_sell=order.buy_or_sell, product_type=order.product_type,
                            exchange=order.exchange, tradingsymbol=order.tradingsymbol,
                            quantity=order.quantity, discloseqty=order.discloseqty, price_type=order.price_type,
                            price=order.price, trigger_price=order.trigger_price,
                            retention=order.retention, remarks=order.remarks)

    def _simulate_order(self, order):
        import random
        order_id = f"SIM_{int(time.time())}_{random.randint(1000, 9999)}"
        return {"stat": "Ok", "order_id": order_id, "result": f"Simulated {order.buy_or_sell} order", "mode": "SIMULATION"}
    
    def _simulate_basket(self, orders):
        return [self._simulate_order(order) for order in orders]
    
    def get_funds(self):
        if self.is_simulation:
            return {"stat": "Ok", "cash": "100000", "margin_used": "0", "margin_held": "0", "availablecash": "100000", "mode": "SIMULATION"}
        return super().get_funds()
    
    def get_positions(self):
        if self.is_simulation:
            return []
        return super().get_positions()
    
    def get_order_history(self):
        if self.is_simulation:
            return []
        return super().get_order_history()

class FlattradeApiPy(ShoonyaApiPy):
    def __init__(self):
        super().__init__(broker="flattrade")
