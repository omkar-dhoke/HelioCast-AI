from flask import Flask, render_template, request
import pandas as pd
import requests
import joblib
from datetime import datetime, timedelta
from io import StringIO
import pdfplumber
import easyocr
from pdf2image import convert_from_bytes
import re
import io
import os

app = Flask(__name__)

# Securely load API Key from environment variables
API_KEY = os.environ.get("WEATHER_API_KEY")

if not API_KEY:
    print("WARNING: WEATHER_API_KEY is missing!")

# Load the machine learning model
model = joblib.load("linear_regression_model.pkl")

@app.route('/subsidies')
def subsidies():
    return render_template('subsidies.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/start-forecast')
def start_forecast():
    return render_template('start-forecast.html')

# notification helper
def send_alert(destination, message):
    """Send alert to email or SMS using configured services.
    - If the destination looks like an email address, attempt SMTP via localhost.
    - If it looks like a phone number, log a placeholder.
    """
    print(f"[ALERT] target {destination}: {message}")

    if "@" in destination:
        # email branch
        try:
            from email.message import EmailMessage
            import smtplib
            msg = EmailMessage()
            msg['Subject'] = 'HelioCast Solar Alert'
            msg['From'] = 'no-reply@heliocast.local'
            msg['To'] = destination
            msg.set_content(message)
            with smtplib.SMTP('localhost') as s:
                s.send_message(msg)
            print("email sent")
        except Exception as e:
            print("email notify failed", e)
    else:
        # assume SMS/phone number
        print(f"SMS placeholder -> {destination}: {message} (Twilio not configured)")


# /////////////////////////////////////////////////////////
def extract_text_pdfplumber(file_bytes):
    """
    Returns:
    - page1_text: text from first page only
    - full_text: text from all pages
    """
    page1_text = ""
    full_text = ""

    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        if pdf.pages:
            page1_text = pdf.pages[0].extract_text() or ""

        for page in pdf.pages:
            full_text += page.extract_text() or ""

    return page1_text, full_text

def extract_text_easyocr(file_bytes):
    reader = easyocr.Reader(['en'], gpu=False)
    images = convert_from_bytes(file_bytes, dpi=300)
    text = ""
    for img in images:
        results = reader.readtext(img)
        for (_, txt, _) in results:
            text += txt + " "
    return text.strip()

def extract_bill_amount(text):
    patterns = [
        r'Bill Amount Rs[:\s]*([\d,]+\.\d{2})',
        r'Rounded Bill\(Rs\)[^\d]*([\d,]+\.\d{2})',
        r'Net Bill Amount[^\d]*([\d,]+\.\d{2})',
        r'Pay Rs\.?\s*([\d,]+\.\d{2})'
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).replace(",", "")

def extract_consumer_number(text):
    """
    Extracts Consumer No / Consumer Number
    Example: Consumer No: 001681453683
    """
    patterns = [
        r'Consumer\s*No[:\s]*([0-9]{10,15})',
        r'Consumer\s*Number[:\s]*([0-9]{10,15})'
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1)

    return None

def extract_consumer_name(page1_text):
    """
    Extracts consumer name from Mahavitaran bill PAGE 1.
    Assumes name appears immediately after Consumer No line.
    """
    blacklist = [
        "electricity", "duty", "calculation", "government",
        "notification", "tariff", "bill", "supply", "charges",
        "rs", "ps"
    ]

    lines = [line.strip() for line in page1_text.splitlines() if line.strip()]

    for i, line in enumerate(lines):
        if "consumer no" in line.lower():
            # Look at next few lines ONLY
            for candidate in lines[i + 1 : i + 6]:
                # Reject if contains digits (addresses, IDs)
                if any(char.isdigit() for char in candidate):
                    continue
                # Reject blacklist words
                if any(word in candidate.lower() for word in blacklist):
                    continue
                # Reject very short / abbreviation lines
                words = candidate.replace(".", "").split()
                if len(words) < 2:
                    continue
                if any(len(word) <= 2 for word in words):
                    continue
                # Prefer ALL CAPS names (most common)
                if candidate.isupper():
                    return candidate
                # Fallback: title case alphabetic name
                if candidate.replace(" ", "").isalpha():
                    return candidate

def extract_consumer_name_from_layout(file_bytes):
    """
    Extract consumer name from PAGE 1 using fixed Y-band and LEFT column only.
    """
    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        page = pdf.pages[0]
        words = page.extract_words(use_text_flow=False)
        name_words = []

        for w in words:
            # Correct vertical band (from debug)
            if 167 <= w["top"] <= 176:
                # LEFT column only (prevents 'Bill Amount Rs:')
                if w["x0"] > 200:
                    continue

                text = w["text"].strip()

                # Reject junk
                if any(char.isdigit() for char in text):
                    continue
                if len(text) <= 1:
                    continue

                name_words.append(w)

        # Sort left to right
        name_words.sort(key=lambda w: w["x0"])
        name = " ".join(w["text"] for w in name_words).strip()
        return name if name else None

# /////////////////////////////////////////////////////////

def extract_city(location_input):
    """
    Clean the location input by removing suffixes like (GPS) or (IP).
    """
    loc = location_input.strip()
    # Remove (GPS) or (IP) ignoring case
    loc = re.sub(r'\s*\((GPS|IP)\)\s*', '', loc, flags=re.IGNORECASE)
    return loc.strip()

@app.route('/')
def index():
    return render_template('index.html')

# /////////////////////////////////////////////////////////
@app.route("/upload-bill", methods=["POST"])
def upload_bill():
    if "bill" not in request.files:
        return {"error": "No file uploaded"}, 400

    file = request.files["bill"]
    file_bytes = file.read()

    # Extract text
    page1_text, full_text = extract_text_pdfplumber(file_bytes)

    # OCR fallback only if page 1 is weak
    if not page1_text or len(page1_text.strip()) < 50:
        page1_text = extract_text_easyocr(file_bytes)

    # Extract fields
    consumer_no = extract_consumer_number(page1_text)
    consumer_name = extract_consumer_name_from_layout(file_bytes)
    bill_amount = extract_bill_amount(full_text)

    print("Consumer Name:", consumer_name)
    print("Consumer No:", consumer_no)
    print("Bill Amount (Monthly):", bill_amount)

    if not bill_amount:
        return {"error": "Could not extract bill amount"}, 422

    # --- UPDATED LOGIC HERE ---
    # 1. Convert to float
    # 2. Divide by 30 (Monthly -> Daily)
    # 3. Round to 1 decimal place
    daily_bill_amount = round(float(bill_amount) / 30, 1)

    return {
        "bill_amount": daily_bill_amount, 
        "consumer_name": consumer_name,
        "consumer_no": consumer_no
    }
# /////////////////////////////////////////////////////////

def calculate_seasonal_generation(forecast_result, num_panels, area, efficiency, show_extra):
    """
    Calculate seasonal generation estimates based on 15-day forecast.
    Returns data for 4 seasons: Winter, Spring, Summer, Autumn
    """
    from datetime import datetime
    
    # Assign days to seasons based on current month
    current_month = datetime.now().month
    
    # Determine which season we're currently in
    if current_month in [12, 1, 2]:
        season_order = ['Winter', 'Spring', 'Summer', 'Autumn']
    elif current_month in [3, 4, 5]:
        season_order = ['Spring', 'Summer', 'Autumn', 'Winter']
    elif current_month in [6, 7, 8]:
        season_order = ['Summer', 'Autumn', 'Winter', 'Spring']
    else:  # 9, 10, 11
        season_order = ['Autumn', 'Winter', 'Spring', 'Summer']
    
    # Calculate average daily generation from 15-day forecast
    total_energy = sum(r['energy_kwh'] for r in forecast_result if r['energy_kwh'])
    avg_daily = total_energy / 15 if total_energy else 0
    
    # Seasonal factors (relative to average)
    # Summer: 20% above average, Spring: 5% above, Autumn: 5% below, Winter: 20% below
    seasonal_factors = {
        'Winter': 0.75,
        'Spring': 1.05,
        'Summer': 1.25,
        'Autumn': 0.90
    }
    
    seasonal_results = []
    for season in season_order:
        factor = seasonal_factors.get(season, 1.0)
        monthly_kwh = avg_daily * 30 * factor
        
        seasonal_results.append({
            'season': season,
            'monthly_kwh': round(monthly_kwh, 1),
            'factor': factor
        })
    
    # Calculate peak and trough
    kwh_values = [s['monthly_kwh'] for s in seasonal_results]
    peak_kwh = max(kwh_values)
    trough_kwh = min(kwh_values)
    peak_season = seasonal_results[kwh_values.index(peak_kwh)]['season']
    trough_season = seasonal_results[kwh_values.index(trough_kwh)]['season']
    
    # Peak-to-trough variance
    variance_pct = round(((peak_kwh - trough_kwh) / peak_kwh * 100), 1) if peak_kwh else 0
    
    return {
        'seasons': seasonal_results,
        'peak_season': peak_season,
        'trough_season': trough_season,
        'variance_pct': variance_pct,
        'peak_kwh': round(peak_kwh, 1),
        'trough_kwh': round(trough_kwh, 1)
    }

@app.route('/forecast', methods=['POST'])
def forecast():
    location = request.form.get("location")
    panels = request.form.get("panels")
    area = request.form.get("area")
    efficiency = request.form.get("efficiency")
    cost = request.form.get("cost")

    # Capture Passthrough OCR Data for PDF Report
    consumer_name = request.form.get("consumer_name", "Valued Customer")
    bill_amount = request.form.get("bill_amount", "0.00")
    
    if not consumer_name.strip(): consumer_name = "Valued Customer"
    if not bill_amount.strip(): bill_amount = "0.00"

    # Use the city name without any further processing.
    city = extract_city(location)
    url = f"https://weather.visualcrossing.com/VisualCrossingWebServices/rest/services/timeline/{city}/next15days?unitGroup=metric&include=days&key={API_KEY}&contentType=csv"
    
    # alert parameters (optional)
    alert_threshold = 0.0
    alert_contact = request.form.get('alert_contact', '').strip()
    try:
        alert_threshold = float(request.form.get('alert_threshold') or 0)
    except ValueError:
        alert_threshold = 0.0

    try:
        response = requests.get(url)
        data = pd.read_csv(StringIO(response.text))
        
        # Extract precip data for Maintenance Alerts
        precip_data = data['precip'].fillna(0).tolist() if 'precip' in data.columns else [0] * 15
        
        # Extract cloud cover data for weather adjustment
        cloud_cover_data = data['cloudcover'].fillna(0).tolist() if 'cloudcover' in data.columns else [0] * 15
        
        # Prepare data to match the model's expected features.
        expected_features = model.feature_names_in_
        data = pd.get_dummies(data, columns=["conditions", "preciptype"], drop_first=True)
        for col in expected_features:
            if col not in data.columns:
                data[col] = 0
        data = data[expected_features]

        # Make predictions for the next 15 days.
        predictions = model.predict(data.head(15))
        today = datetime.now()

        result = []
        for i, solar_mj in enumerate(predictions):
            date = (today + timedelta(days=i)).strftime("%d-%m-%Y")
            cloud_cover = cloud_cover_data[i] if i < len(cloud_cover_data) else 0
            
            # Adjust solar generation based on cloud cover
            cloud_factor = max(0.1, 1 - (cloud_cover / 100) * 0.85)
            adjusted_solar_mj = solar_mj * cloud_factor
            
            record = {
                "date": date,
                "solar_mj": round(solar_mj, 2),
                "adjusted_solar_mj": round(adjusted_solar_mj, 2),
                "cloud_cover": round(cloud_cover, 1),
                "cloud_factor": round(cloud_factor, 2),
                "precip": precip_data[i] if i < len(precip_data) else 0,
                "energy_kwh": None,
                "savings": None,
                "co2": None
            }

            if panels and area and efficiency and cost:
                # Use adjusted solar MJ that factors in cloud cover
                energy_kwh_per_m2 = adjusted_solar_mj * 0.27778
                total_energy_kwh = energy_kwh_per_m2 * float(area) * (float(efficiency)/100)
                savings = total_energy_kwh * float(cost)
                co2_avoided = total_energy_kwh * 0.82

                record["energy_kwh"] = round(total_energy_kwh, 2)
                record["savings"] = round(savings, 2)
                record["co2"] = round(co2_avoided, 2)

            result.append(record)

        # ============================================== 
        # SEASONAL PERFORMANCE CALCULATION
        # ==============================================
        seasonal_data = calculate_seasonal_generation(
            result, 
            float(panels) if panels else 1,
            float(area) if area else 10,
            float(efficiency) if efficiency else 14,
            bool(panels and area and efficiency and cost)
        )

        # check alerts
        if alert_threshold > 0 and alert_contact:
            low_days = [r['date'] for r in result if r.get('energy_kwh') is not None and r['energy_kwh'] < alert_threshold]
            if low_days:
                msg = (f"Forecasted generation below {alert_threshold} kWh on "
                       f"{', '.join(low_days)} for {city.title()}. ")
                send_alert(alert_contact, msg)

        return render_template(
            "result_new.html", 
            location=city.title(), 
            result=result, 
            show_extra=bool(panels and area and efficiency and cost),
            total_energy=sum(r['energy_kwh'] for r in result if r['energy_kwh']),
            total_savings=sum(r['savings'] for r in result if r['savings']),
            total_co2=sum(r['co2'] for r in result if r['co2']),
            consumer_name=consumer_name,
            bill_amount=bill_amount,
            num_panels=panels,
            seasonal_data=seasonal_data
        )

    except Exception as e:
        return f"Error occurred: {e}"

@app.route('/api/payback', methods=['POST'])
def calculate_payback():
    d = request.json
    system_kw = (d['num_panels'] * d['watt_per_panel']) / 1000
    total_cost = system_kw * d['cost_per_kwp']

    # PM Surya Ghar subsidy
    if system_kw <= 2: subsidy = 60000
    elif system_kw <= 3: subsidy = 78000
    else: subsidy = 108000
    net_cost = max(total_cost - subsidy, 0)

    annual_gen = system_kw * 0.78 * d['solar_hours'] * 365
    tariff = d['tariff']
    escalation = d['escalation_pct'] / 100
    degradation = d['degradation_pct'] / 100
    self_consume = d['self_consume_pct'] / 100
    export_rate = d['export_rate']

    cum_savings = 0
    payback_year = None
    yr1_savings = 0

    for y in range(1, 26):
        gen = annual_gen * ((1 - degradation) ** (y - 1))
        current_tariff = tariff * ((1 + escalation) ** (y - 1))
        savings = (gen * self_consume * current_tariff) + (gen * (1 - self_consume) * export_rate)
        if y == 1: yr1_savings = savings
        prev = cum_savings
        cum_savings += savings
        if payback_year is None and cum_savings >= net_cost:
            payback_year = (y - 1) + (net_cost - prev) / savings
            
    import math
    if payback_year is None:
        payback_year = 25.0
    
    payback_year = max(0.1, payback_year)

    return {
        "system_size_kw": round(system_kw, 2),
        "total_cost": int(total_cost),
        "net_cost_after_subsidy": int(net_cost),
        "annual_generation_kwh": int(annual_gen),
        "year1_savings": int(yr1_savings),
        "payback_years": round(payback_year, 1),
        "break_even_year": 2026 + math.ceil(payback_year),
        "lifetime_savings": int(cum_savings)
    }

if __name__ == '__main__':
    # host='0.0.0.0' makes the server accessible to other devices on the network
    app.run(host='0.0.0.0', port=5000, debug=True, use_reloader=True)
