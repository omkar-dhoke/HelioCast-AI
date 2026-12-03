# HelioCast: AI-Based Solar Energy Forecasting

HelioCast is a Flask-based solar energy forecasting and financial analytics application. It combines weather forecasts, a pre-trained machine learning model and solar panel specifications to estimate electricity generation, potential cost savings and carbon emission reductions over a 15-day period.

The project was developed as a B.E. Information Technology major project at Atharva College of Engineering (2025–26).

## Problem Statement

Solar energy generation varies with weather conditions and geographical location. HelioCast helps households and small-scale solar users understand expected generation and evaluate the potential financial and environmental benefits of rooftop solar systems.

## Key Features

- Location-based 15-day solar energy forecasting using the Visual Crossing Weather API.
- Automatic location detection using browser geolocation or IP-based lookup.
- Solar radiation estimation using a pre-trained Linear Regression model and a cloud-cover adjustment.
- Estimated electricity generation (kWh), cost savings (₹) and CO₂ emissions avoided based on panel area, efficiency and electricity tariff.
- Electricity bill processing using PDF text extraction and OCR.
- Interactive forecast charts, daily results, seasonal estimates and downloadable PDF reports.
- Solar payback calculator with installation cost, subsidy assumptions, degradation, tariff escalation, self-consumption and export assumptions.
- Appliance scheduling and maintenance recommendations.

## Technology Stack

| Component | Technology |
| --- | --- |
| Programming language | Python |
| Backend | Flask |
| Machine learning | Scikit-learn, Linear Regression, Joblib |
| Data processing | Pandas, NumPy |
| Weather data | Visual Crossing Weather API, Requests |
| PDF and OCR | pdfplumber, EasyOCR, pdf2image, PyTorch, Pillow |
| Frontend | HTML, CSS, JavaScript, Jinja2 |
| Visualization and reporting | Chart.js, jsPDF, html2canvas |
| Geolocation | Browser Geolocation, OpenStreetMap Nominatim, ipapi.co |
| Deployment configuration | Docker, Gunicorn, serverless Flask entry point |

## How It Works

1. The user enters a location and optional solar system specifications or uploads an electricity bill.
2. The backend retrieves daily weather forecasts for the next 15 days.
3. Weather features are encoded and aligned with the saved Linear Regression model.
4. The model estimates solar radiation, followed by a rule-based cloud-cover adjustment.
5. Mathematical calculations convert the adjusted radiation into estimated electricity generation, savings and CO₂ reduction.
6. Results are presented through an interactive dashboard and downloadable reports.

### Core Calculations

- Electricity generation (kWh) = adjusted solar radiation (MJ/m²) × 0.27778 × total panel area (m²) × panel efficiency (decimal)
- Potential savings (₹) = estimated electricity generation (kWh) × electricity tariff (₹/kWh)
- Estimated CO₂ avoided (kg) = estimated electricity generation (kWh) × 0.82


## Project Structure

```text
solar-forecast-plugin/
├── api/                         # Alternate Flask deployment entry point
├── static/                      # CSS, images and subsidy data
├── templates/                   # Jinja2 HTML pages
├── app.py                       # Main Flask application
├── linear_regression_model.pkl  # Pre-trained model
├── payback_card_snippet.html    # Payback UI reference
├── payback_route_snippet.py     # Alternate payback logic reference
├── requirements.txt             # Python dependencies
├── Dockerfile                   # Container configuration
├── Procfile                     # Gunicorn startup configuration
├── .gitignore
└── README.md
```

## Installation and Local Setup

### Prerequisites

- Python 3.12 is recommended for the updated local dependency configuration.
- A Visual Crossing Weather API key.
- Poppler installed and available on PATH if scanned PDF OCR is needed.

### 1. Clone the repository

Clone this repository and open a terminal in the project root.

### 2. Create a virtual environment (Windows PowerShell)

```powershell
python -m venv venv
venv\Scripts\Activate
```

### 3. Install dependencies

```powershell
python -m pip install -r requirements.txt
```

### 4. Configure the weather API key

Obtain a key from [Visual Crossing](https://www.visualcrossing.com/weather-api) and set it in the current PowerShell session:

```powershell
$env:WEATHER_API_KEY = "YOUR_API_KEY"
```

The environment variable must be set again when a new terminal session is opened.

### 5. Run the application

```powershell
python app.py
```

Open [http://localhost:5000](http://localhost:5000) in a web browser.

## Project Team

- Omkar Dhoke
- Siddhant Gangavane
- Rohan Ghadage
- Sahil Ghodvinde

## Research Paper

[*An AI-Powered Solar Management Suite Integrating Precision Forecasting, Smart Scheduling, and Financial Analytics*, IJRASET, Volume 14, Issue III, March 2026.](https://doi.org/10.22214/ijraset.2026.78229)

