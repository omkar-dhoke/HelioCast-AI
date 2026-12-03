# =======================================================
# 2. Flask Backend Route Snippet
# Add this route to your existing app.py file
# Ensure you have imported `request` from flask
# =======================================================

@app.route('/api/payback', methods=['POST'])
def calculate_payback():
    data = request.json
    
    # Extract inputs and convert to floats
    cost = float(data.get('installation_cost', 0))
    annual_gen = float(data.get('annual_generation', 0))
    tariff = float(data.get('current_tariff', 0))
    export_rate = float(data.get('export_rate', 0))
    
    # Sliders are percentages, convert to decimal
    escalation = float(data.get('tariff_escalation', 0)) / 100
    degradation = float(data.get('degradation_rate', 0)) / 100
    self_consumption = float(data.get('self_consumption', 0)) / 100
    
    # ----------------------------------------------------
    # PM Surya Ghar Subsidy calculation
    # Rule of thumb: Assumes ~1400 kWh/year = 1 kW system.
    # Subsidy: ₹30,000/kW up to 2kW, ₹18,000 for 3rd kW, max ₹78,000.
    # ----------------------------------------------------
    kw_capacity = annual_gen / 1400.0
    
    if kw_capacity <= 2:
        subsidy = kw_capacity * 30000
    elif kw_capacity <= 3:
        subsidy = 60000 + ((kw_capacity - 2) * 18000)
    else:
        subsidy = 78000
        
    subsidy = min(subsidy, 78000)  # Capped at 78,000
    
    # Ensure subsidy doesn't exceed total cost
    subsidy = min(subsidy, cost)
    net_cost = max(cost - subsidy, 0)
    
    # ----------------------------------------------------
    # Year-by-Year Simulation Loop (25 Years timeline)
    # ----------------------------------------------------
    total_savings = 0
    payback_years = None
    year1_savings = 0
    
    for year in range(1, 26):
        # Apply degradation compounded annually
        gen_this_year = annual_gen * ((1 - degradation) ** (year - 1))
        
        # Split into self consumed (offsets grid usage) and exported (earned via net metering)
        consumed = gen_this_year * self_consumption
        exported = gen_this_year * (1 - self_consumption)
        
        # Apply tariff escalation compounded annually
        current_tariff = tariff * ((1 + escalation) ** (year - 1))
        
        # Savings = (Value of energy not bought) + (Value of energy sold)
        savings_this_year = (consumed * current_tariff) + (exported * export_rate)
        
        # Save Year 1 savings explicitly
        if year == 1:
            year1_savings = savings_this_year
            
        total_savings += savings_this_year
        
        # Determine exact fractional payback year when net cost is recovered
        if total_savings >= net_cost and payback_years is None:
            previous_savings = total_savings - savings_this_year
            remaining_cost = net_cost - previous_savings
            fractional_year = remaining_cost / savings_this_year
            payback_years = (year - 1) + fractional_year
            
    # If the system never pays back within 25 years
    if payback_years is None:
        payback_years = 25.0
        
    return {
        "payback_years": round(payback_years, 2),
        "net_cost": round(net_cost, 0),
        "subsidy_amount": round(subsidy, 0),
        "year1_savings": round(year1_savings, 0)
    }
