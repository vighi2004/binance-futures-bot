# Binance Futures Testnet Trading Bot

A Python 3.10+ command-line trading bot for **Binance USDT-M Futures Testnet**.  
Supports MARKET and LIMIT orders for both BUY and SELL sides, with structured
logging and full exception handling.

---

## Project Structure

```
bot/
├── client.py       # API layer — wraps python-binance, handles credentials & logging
├── cli.py          # CLI layer — argparse interface with input validation
├── requirements.txt
├── README.md
└── bot.log         # Created automatically at runtime (rotating, max 5 MB × 4 files)
```

---

## Prerequisites

| Requirement | Version |
|---|---|
| Python | 3.10 or newer |
| pip | latest recommended |

---

## 1 — Get Testnet API Keys

1. Go to [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Log in (GitHub OAuth is accepted).
3. Navigate to **API Management → Create API**.
4. Copy your **API Key** and **Secret Key** — you will not see the secret again.

> Testnet keys work only on the Testnet endpoint. They have no real monetary value.

---

## 2 — Clone / Download

```bash
# If you have git
git clone <your-repo-url>
cd <repo-root>
```

Or simply place `client.py`, `cli.py`, and `requirements.txt` in a folder called `bot/`.

---

## 3 — Create a Virtual Environment

```bash
python -m venv .venv

# Activate (macOS / Linux)
source .venv/bin/activate

# Activate (Windows PowerShell)
.venv\Scripts\Activate.ps1
```

---

## 4 — Install Dependencies

```bash
pip install -r bot/requirements.txt
```

---

## 5 — Configure Credentials

Create a file named **`.env`** in the **same directory you run the bot from**
(i.e., the folder that contains `bot/`):

```dotenv
# .env  — DO NOT commit this file to version control
BINANCE_TESTNET_API_KEY=your_testnet_api_key_here
BINANCE_TESTNET_API_SECRET=your_testnet_api_secret_here
```

> **Security note:** `.env` is loaded by `python-dotenv` at runtime. Never
> hard-code credentials in source files or commit `.env` to git.  
> Add `.env` to your `.gitignore`:
> ```
> echo ".env" >> .gitignore
> ```

If you prefer, you can export the variables directly in your shell instead:

```bash
export BINANCE_TESTNET_API_KEY="your_key"
export BINANCE_TESTNET_API_SECRET="your_secret"
```

---

## 6 — Run the Bot

All commands are run from the **project root** (the folder containing `bot/`):

### Test connectivity
```bash
python bot/cli.py ping
```

### Show account balances
```bash
python bot/cli.py balance
```

### Show position for a symbol
```bash
python bot/cli.py position --symbol BTCUSDT
```

### Place a MARKET BUY order
```bash
python bot/cli.py order --symbol BTCUSDT --side BUY --type MARKET --qty 0.001
```

### Place a MARKET SELL order
```bash
python bot/cli.py order --symbol BTCUSDT --side SELL --type MARKET --qty 0.001
```

### Place a LIMIT BUY order
```bash
python bot/cli.py order --symbol BTCUSDT --side BUY --type LIMIT --qty 0.001 --price 20000
```

### Place a LIMIT SELL order (with custom time-in-force)
```bash
python bot/cli.py order --symbol ETHUSDT --side SELL --type LIMIT --qty 0.01 --price 3500 --tif IOC
```

### List open orders (all symbols)
```bash
python bot/cli.py orders
```

### List open orders (filtered by symbol)
```bash
python bot/cli.py orders --symbol BTCUSDT
```

### Cancel an order
```bash
python bot/cli.py cancel --symbol BTCUSDT --order-id 123456789
```

### Enable verbose / DEBUG console output
```bash
python bot/cli.py -v order --symbol BTCUSDT --side BUY --type MARKET --qty 0.001
```

### Use a custom .env path
```bash
python bot/cli.py --env /path/to/my/secrets.env ping
```

---

## 7 — Argument Reference

### Global flags

| Flag | Default | Description |
|---|---|---|
| `-v`, `--verbose` | off | Print DEBUG messages to console (always written to `bot.log`) |
| `--env PATH` | `.env` | Path to credentials file |

### `order` sub-command

| Argument | Required | Description |
|---|---|---|
| `--symbol` | Yes | Trading pair, e.g. `BTCUSDT`, `ETHUSDT` |
| `--side` | Yes | `BUY` or `SELL` |
| `--type` | Yes | `MARKET` or `LIMIT` |
| `--qty` | Yes | Quantity in base asset (e.g. `0.001` for BTCUSDT) |
| `--price` | LIMIT only | Limit price in USDT |
| `--tif` | No (LIMIT) | Time-in-force: `GTC` (default), `IOC`, `FOK` |

---

## 8 — Validation Rules

The CLI validates all inputs before calling the API:

| Input | Rule |
|---|---|
| `--symbol` | Non-empty, letters only, auto-uppercased |
| `--side` | Must be `BUY` or `SELL` |
| `--type` | Must be `MARKET` or `LIMIT` |
| `--qty` | Must be positive and ≥ symbol minimum |
| `--price` | Required & positive for LIMIT; must be absent for MARKET |
| `--tif` | Must be `GTC`, `IOC`, or `FOK` |

---

## 9 — Logging

| Destination | Level | Format |
|---|---|---|
| `bot.log` (rotating) | DEBUG | timestamp \| level \| module \| function \| message |
| Console | INFO (DEBUG with `-v`) | same |

The log file rotates at **5 MB** and keeps **3 backups** (`bot.log`, `bot.log.1`, `bot.log.2`, `bot.log.3`).

---

## 10 — Exception Handling

| Exception | Meaning | Bot behaviour |
|---|---|---|
| `EnvironmentError` | Missing credentials | Prints clear message, exits 1 |
| `ValidationError` | Bad CLI argument | Prints what is wrong, exits 1 |
| `ClientError` (4xx) | Bad request / auth / balance | Logs code + message, prints friendly error, exits 1 |
| `ServerError` (5xx) | Binance outage | Logs and prints, exits 1 |
| Unexpected | Bug / network | Logs full traceback, prints message, exits 1 |

---

## 11 — Common Errors

| Error | Likely cause | Fix |
|---|---|---|
| `BINANCE_TESTNET_API_KEY is missing` | `.env` not found or empty | Create `.env` in project root |
| Binance code `-2014` | Invalid API key format | Re-generate keys on Testnet |
| Binance code `-1111` | Precision error on quantity | Round `--qty` to allowed decimals |
| Binance code `-2019` | Margin insufficient | Add Testnet USDT to your account |
| Binance code `-1013` | Quantity below minimum | Increase `--qty` |

---

## 12 — Security Checklist

- [ ] `.env` is in `.gitignore`
- [ ] No credentials hard-coded in source files
- [ ] Testnet keys are used (not Mainnet keys)
- [ ] Virtual environment is activated before running

---

## License

This project is provided for educational purposes. Use at your own risk.
