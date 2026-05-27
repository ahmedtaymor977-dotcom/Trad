# assets_list.py

ASSETS = {
    "forex": [
        "USD/ARS OTC", "USD/BDT OTC", "USD/COP OTC", "USD/EGP OTC", "USD/INR OTC",
        "USD/JPY OTC", "USD/PHP OTC", "USD/PKR OTC", "USD/SGD OTC", "YER/USD OTC",
        "ZAR/USD OTC", "CHF/NOK OTC", "USD/BRL OTC", "CHF/JPY OTC", "KES/USD OTC",
        "USD/IDR OTC", "USD/VND OTC", "AUD/CAD OTC", "AUD/CHF OTC", "LBP/USD OTC",
        "NZD/USD OTC", "AUD/JPY OTC", "EUR/GBP", "EUR/USD", "GBP/AUD", "GBP/CAD",
        "GBP/CHF", "GBP/USD", "USD/CAD", "USD/CHF", "USD/JPY", "EUR/CHF", "CAD/JPY",
        "MAD/USD OTC", "USD/CNH OTC", "TND/USD OTC", "USD/THB OTC", "OMR/CNY OTC",
        "UAH/USD OTC", "EUR/HUF OTC", "USD/RUB OTC", "BHD/CNY OTC", "EUR/NZD OTC",
        "USD/CAD OTC", "USD/CLP OTC", "JOD/CNY OTC", "USD/MYR OTC", "EUR/GBP OTC",
        "SAR/CNY OTC", "QAR/CNY OTC", "USD/DZD OTC", "AED/CNY OTC", "GBP/USD OTC",
        "USD/MXN OTC", "EUR/JPY", "GBP/JPY", "AUD/CAD", "AUD/CHF", "AUD/JPY", "AUD/USD",
        "CAD/CHF", "CHF/JPY", "EUR/AUD", "EUR/CAD", "AUD/NZD OTC", "AUD/USD OTC",
        "CAD/CHF OTC", "EUR/JPY OTC", "EUR/RUB OTC", "EUR/TRY OTC", "EUR/USD OTC",
        "GBP/AUD OTC", "GBP/JPY OTC", "NGN/USD OTC", "NZD/JPY OTC"
    ],
    "crypto": [
        "Polygon OTC", "Ethereum", "Dash", "BCH/EUR", "BCH/GBP", "BCH/JPY",
        "BTC/GBP", "BTC/JPY", "Bitcoin", "Chainlink", "Bitcoin OTC", "Chainlink OTC",
        "Cardano OTC", "Solana OTC", "Avalanche OTC", "Polkadot OTC", "TRON OTC",
        "Litecoin OTC", "BNB OTC", "Ethereum OTC", "Toncoin OTC", "Bitcoin ETF OTC",
        "Dogecoin OTC"
    ],
    "commodities": [
        "Brent Oil OTC", "Silver OTC", "Gold OTC", "Natural Gas OTC", "Platinum spot OTC",
        "WTI Crude Oil OTC", "Brent Oil", "WTI Crude Oil", "XAG/EUR", "Silver",
        "XAU/EUR", "Gold", "Natural Gas", "Palladium spot", "Palladium spot OTC", "Platinum spot"
    ],
    "stocks": [
        "Apple", "American Express", "Boeing Company", "FACEBOOK INC", "Johnson & Johnson",
        "JPMorgan Chase & Co", "Microsoft", "Pfizer Inc", "Tesla", "Alibaba", "Citigroup Inc",
        "Netflix", "Cisco", "ExxonMobil", "McDonald's", "Intel"
    ],
    "stocks_otc": [
        "Pfizer Inc OTC", "VISA OTC", "ExxonMobil OTC", "FedEx OTC", "American Express OTC",
        "GameStop Corp OTC", "Advanced Micro Devices OTC", "Cisco OTC", "Tesla OTC",
        "Alibaba OTC", "Netflix OTC", "Intel OTC", "Apple OTC", "Palantir Technologies OTC",
        "Boeing Company OTC", "FACEBOOK INC OTC", "McDonald's OTC", "Amazon OTC",
        "Citigroup Inc OTC", "Marathon Digital Holdings OTC", "Johnson & Johnson OTC",
        "Microsoft OTC", "VIX OTC", "Coinbase Global OTC"
    ],
    "indices_otc": [
        "AUS 200 OTC", "100GBP OTC", "D30EUR OTC", "DJI30 OTC", "E35EUR OTC",
        "E50EUR OTC", "F40EUR OTC", "JPN225 OTC", "US100 OTC", "SP500 OTC"
    ],
    "indices": [
        "AEX 25", "CAC 40", "D30/EUR", "DJI30", "E35EUR", "E50/EUR", "F40/EUR",
        "HONG KONG 33", "JPN225", "US100", "SMI 20"
    ]
}

def get_all_assets():
    """إرجاع قائمة مسطحة بجميع الأصول"""
    all_assets = []
    for category in ASSETS.values():
        all_assets.extend(category)
    return all_assets

def get_assets_by_category(category):
    """إرجاع قائمة أصول لفئة محددة"""
    return ASSETS.get(category, [])