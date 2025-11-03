import requests
import pandas as pd
import re

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://lalpurjanepal.com.np/",
    "Origin": "https://lalpurjanepal.com.np",
}

url = "https://backend.lalpurjanepal.com.np/properties/properties/"

purposes = ['sale', 'rent']
categories = ['house', 'land', 'flat', 'apartment', 'business']
cleaned_data = []


def parse_price(text: str) -> int:
    if not isinstance(text, str):
        return None
    text = text.lower().replace("per month", "").strip()
    pattern = r'(?:(\d+)\s*crore)?\s*(?:(\d+)\s*lakh)?\s*(?:(\d+)\s*thousand)?'
    match = re.search(pattern, text)
    if not match:
        return None
    crore = match.group(1)
    lakh = match.group(2)
    thousand = match.group(3)
    return ((int(crore) * 10000000) if crore else 0) + \
           ((int(lakh) * 100000) if lakh else 0) + \
           ((int(thousand) * 1000) if thousand else 0)


for page in range(1, 4):
    for pur in purposes:
        for category in categories:
            params = {
                "search": "",
                "city": "",
                "ordering": "",
                "is_owner_property": "null",
                "purpose": pur,
                "property_type": "",
                "category": category,
                "min_price": "",
                "max_price": "",
                "page": page
            }

            try:
                response = requests.get(url, headers=headers, params=params)
                if response.status_code != 200:
                    print(f" HTTP {response.status_code} for {response.url}")
                    continue

                data = response.json()

                if 'results' not in data:
                    print(f" No 'results' key for {response.url}")
                    print("Returned JSON:", data)
                    continue

                for item in data['results']:
                    desc = item.get('description', '').replace(
                        "'", "").strip().lower()

                bath = None
                bed = None
                pattern = r'(?i)(\d+)\s*(bath\s*room(?:s)?|bed\s*room(?:s)?)'
                matche = re.findall(pattern, desc)
                for number, label in matche:
                    num = int(number)
                if 'bath' in label:
                    bath = num
                elif 'bed' in label:
                    bed = num
                bathroom = bath if bath is not None else (
                    item.get('bath_room', '') if item.get(
                        'bath_room') is not None else 2
                )
                bedroom = bed if bed is not None and bed != 0 else (
                    item.get('bed_room', '') if item.get(
                        'bed_room') is not None else 2
                )

                for item in data['results']:
                    area_unit = str(
                        item.get('total_area_unit_value', '')).lower().strip()
                    raw_area = item.get('total_area')

                    try:
                        area_value = float(raw_area)
                    except:
                        area_value = None

                    area_sqft = None
                    if area_value is not None:
                        if area_unit == 'aana':
                            area_sqft = area_value * 342.25
                        elif area_unit in ['sqft', 'sq. ft.', 'sq ft']:
                            area_sqft = area_value
                        elif area_unit in ['sq meter', 'sqm', 'sq. meter']:
                            area_sqft = area_value * 10.7639
                        elif area_unit == 'ropani':
                            area_sqft = area_value * 5476

                    cleaned_data.append({
                        'city': item.get('city_value', 'N/A'),
                        'price': parse_price(item.get('display_price', 'N/A')),
                        'area': area_sqft,
                        'category': item.get('category', 'N/A'),
                        'purpose': item.get('purpose', 'N/A'),
                        "location": item.get('city', 'N/A'),
                        'bedroom': bedroom,
                        'bathroom': bathroom
                    })

            except Exception as e:
                print("dddddd Exception during request:", e)
                continue

df = pd.DataFrame(cleaned_data)
print(f"\n Total records collected: {len(df)}")
print("Unique purposes:", df['purpose'].unique())
print(df['category'].unique())
print("Sample data:")
print(df.head())

# Optionally save:
df.to_csv('realestate.csv', index=False)
