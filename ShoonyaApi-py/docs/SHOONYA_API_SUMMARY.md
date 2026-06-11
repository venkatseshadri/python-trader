# Shoonya API Documentation Summary (PDF v2025)

## Authentication Flow (OAuth-like)

1. **Redirect** user to Shoonya login page
2. **Get code** from redirect URL after successful login
3. **Generate checksum**: SHA-256 of `client_id + secret_key + code` (no spaces)
4. **POST** to `/NorenWClientAPI/GenAcsTok` with `jData={"code": "...", "checksum": "..."}`
5. **Response** contains `access_token`, `refresh_token`, `expires_in`

## Key Endpoints

| Endpoint | Purpose |
|----------|---------|
| `/NorenWClientAPI/GenAcsTok` | OAuth token generation |
| `/NorenWClientTP/Logout` | Logout |
| `/NorenWClientAPI/UserDetails` | Get user profile, products, exchanges |
| `/NorenWClientAPI/ClientDetails` | Get client details |
| `/NorenWClientAPI/MWList` | Get watchlist names |
| `/NorenWClientAPI/MarketWatch` | Get watchlist contents |
| `/NorenWClientAPI/SearchScrip` | Search symbols |
| `/NorenWClientAPI/GetQuotes` | Get quotes |
| `/NorenWClientAPI/PlaceOrder` | Place order |
| `/NorenWClientAPI/ModifyOrder` | Modify order |
| `/NorenWClientAPI/CancelOrder` | Cancel order |
| `/NorenWClientAPI/OrderBook` | Order book |
| `/NorenWClientAPI/TradeBook` | Trade book |
| `/NorenWClientAPI/PositionBook` | Positions |
| `/NorenWClientAPI/Holdings` | Holdings |
| `/NorenWClientAPI/Limits` | Limits & margin |
| `/NorenWClientAPI/GetOrderMargin` | Calculate order margin |

## Products (prd)

| Code | Name |
|------|------|
| C | Delivery |
| I | Intraday |
| H | High Leverage |
| B | Bracket Order |

## Exchanges (exch)

- NSE (National Stock Exchange)
- BSE (Bombay Stock Exchange)
- NFO (NSE Futures & Options)
- MCX (Commodities)
- CDS (Currency Derivatives)
- NCX, BSTAR, BCD

## Credentials Format

```yaml
user: FA333160        # uid (user id)
vc: FA333160_U        # vendor code
secret: <oauth_secret>  # OAuth secret key
```

## API Response Fields

- **stat**: "Ok" or "Not_Ok"
- **emsg**: Error message (on failure)
- **access_token**: Session token (required in Authorization header)
- **susertoken**: User session token
- **exarr**: Enabled exchanges array
- **prarr**: Enabled products array

## Base URL

- **Production**: `https://api.shoonya.com`
- **Test**: `https://apitest.kambala.co.in`

---
*Source: Shoonya API Documentation PDF (99 pages)*