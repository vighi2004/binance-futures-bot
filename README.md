# Binance Futures Testnet Trading Bot

A Python-based trading bot that places Market and Limit orders on Binance Futures Testnet (USDT-M). The application supports BUY and SELL orders, input validation, logging, and error handling through a command-line interface.

## Features

* Place MARKET orders
* Place LIMIT orders
* Supports BUY and SELL sides
* Input validation
* Error handling for API and network issues
* Logging of requests, responses, and errors
* Binance Futures Testnet integration

## Project Structure

```text
binance-futures-bot/
├── bot/
│   ├── client.py
│   ├── orders.py
│   ├── validators.py
│   ├── logging_config.py
│   └── cli.py
├── logs/
├── README.md
├── requirements.txt
└── .gitignore
```

## Prerequisites

* Python 3.9+
* Binance Futures Testnet Account
* Binance Testnet API Key and Secret

## Installation

Clone the repository:

```bash
git clone https://github.com/vighi2004/binance-futures-bot.git
cd binance-futures-bot
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Configuration

Create a `.env` file in the project root:

```env
API_KEY=your_binance_testnet_api_key
API_SECRET=your_binance_testnet_api_secret
```

## Usage

### Market Order

```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

### Limit Order

```bash
python cli.py --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.001 --price 100000
```

## Example Output

Order Request Summary:

* Symbol: BTCUSDT
* Side: BUY
* Order Type: MARKET
* Quantity: 0.001

Order Response:

* Order ID: 12345678
* Status: FILLED
* Executed Quantity: 0.001

## Logging

The application records:

* API requests
* API responses
* Order execution details
* Validation errors
* Network/API exceptions

Logs are stored in the `logs/` directory.

## Error Handling

The application handles:

* Invalid symbols
* Invalid quantities
* Missing parameters
* Binance API errors
* Network failures

## Screenshots

### Market Order Execution
<img width="972" height="759" alt="image" src="https://github.com/user-attachments/assets/0a7ac8fd-26c7-4424-a4eb-de16595f78a9" />
### Limit Order Execution
<img width="952" height="777" alt="image" src="https://github.com/user-attachments/assets/b02050de-ec62-4473-b8f9-90dd27a3b742" />

## Assumptions

* Binance Futures Testnet is available.
* Users provide valid API credentials.
* Internet connection is available during execution.

## Author

Vighnesh Takke
