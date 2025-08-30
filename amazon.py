import os
import requests
import json
import csv

# -------------------------------
# 1. Setup API key
# -------------------------------
# Either set in terminal: export SERPAPI_API_KEY="your_key"
# or hardcode it here:

API_KEY = os.getenv("SERPAPI_API_KEY") or "4d3255e65a49a89e40d9858327251ab9b6698e46b04c21a6c5f601a99063d83e"

# -------------------------------
# 2. Define base parameters
# -------------------------------
params = {
    "api_key": API_KEY,
    "engine": "amazon",
    "amazon_domain": "amazon.ae",   # change to 'amazon.in' for India, etc.
    "k": "iphone",                   # keyword to search
    "page": 1,                       # start from page 1
    "s": "price-desc-rank"           # sorting (example: highest to lowest price)
}

# -------------------------------
# 3. Fetch paginated results
# -------------------------------
all_results = []
page = 1

while True:
    params["page"] = page
    response = requests.get("https://serpapi.com/search", params=params)
    data = response.json()

    organic_results = data.get("organic_results")
    if not organic_results:
        break

    all_results.extend(organic_results)
    print(f"Fetched page {page}, total results: {len(all_results)}")
    page += 1

# -------------------------------
# 4. Extract useful fields
# -------------------------------
scraped_data = []
for item in all_results:
    # Handle price field - it can be a dict with "raw" key or a direct string
    price = item.get("price")
    if isinstance(price, dict):
        price_value = price.get("raw")
    elif isinstance(price, str):
        price_value = price
    else:
        price_value = None
    
    scraped_data.append({
        "title": item.get("title"),
        "asin": item.get("asin"),
        "thumbnail": item.get("thumbnail"),
        "price": price_value,
        "rating": item.get("rating"),
        "reviews": item.get("reviews"),
        "link": item.get("link"),
    })

# -------------------------------
# 5. Export to CSV
# -------------------------------
fieldnames = ["title", "asin", "thumbnail", "price", "rating", "reviews", "link"]

with open("amazon_results.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(scraped_data)

print("✅ Data exported successfully to amazon_results.csv")
