import socket
import requests.packages.urllib3.util.connection as urllib3_cn

# FORCE IPV4 ONLY: This ensures the Token Exchange uses 187.77.188.100
def force_ipv4():
    urllib3_cn.allowed_gai_family = lambda: socket.AF_INET

force_ipv4()
