# business_logic.py (CONFIRMED CODE)

from db_manager import get_all_master_data, get_compliance_limits, get_master_data_with_filters
import pandas as pd
import smtplib
from email.mime.text import MIMEText

# Environment Department ke Modules
DEPARTMENTS_TO_SPLIT = [
    'Air_Emissions',         
    'Water_Treatment',       
    'Waste_Management',      
    'Safety_Incidents'       
]

# Note: get_master_data_with_filters ab db_manager se import ho raha hai aur wahin filter karta hai.

def check_compliance_status(df):
    """Dataframe mein Compliance Status check karta hai (Dynamic Limits use karke)."""
    if df.empty:
        return df

    # Value column ko robustly numeric banana
    df['Value'] = pd.to_numeric(df['Value'], errors='coerce') 
    df['Compliance_Status'] = '🟢 GREEN (Compliant)'
    df['CAR_Required'] = False
    
    df_limits = get_compliance_limits()
    if df_limits.empty:
        df['Compliance_Status'] = '🟠 AMBER (No Limits Set)'
        return df

    LIMITS_DICT = df_limits.set_index('Parameter').T.to_dict()
    
    for index in df.index:
        param = df.loc[index, 'Parameter']
        value = df.loc[index, 'Value']
        
        # Check for NaN values which resulted from 'coerce' (invalid data)
        if pd.isna(value): continue

        if param in LIMITS_DICT:
            limit = LIMITS_DICT[param]
            max_l = limit.get('Max_Limit', float('inf'))
            min_l = limit.get('Min_Limit', float('-inf'))
            
            # Check Max Limit (RED)
            if value > max_l:
                df.loc[index, 'Compliance_Status'] = '🔴 RED (Non-Compliant)'
                df.loc[index, 'CAR_Required'] = True
                
            # Check Min Limit (AMBER/Warning)
            elif value < min_l:
                df.loc[index, 'Compliance_Status'] = '🟠 AMBER (Below Min Limit)'
            
            # Check for Near Miss/Warning (between 80% of max limit)
            elif value > max_l * 0.8 and value <= max_l:
                if df.loc[index, 'Compliance_Status'] == '🟢 GREEN (Compliant)':
                    df.loc[index, 'Compliance_Status'] = '🟡 YELLOW (Near Limit)'
                    
    return df

def get_consolidated_report_summary():
    """Saare EHS modules ka data jodkar report summary (Average Value) banata hai."""
    df_combined = get_all_master_data() 
    
    if df_combined.empty:
        return pd.DataFrame()
        
    df_combined = check_compliance_status(df_combined) 
        
    df_summary = df_combined.groupby('Department')['Value'].mean().reset_index()
    df_summary.rename(columns={'Value': 'Avg_Monitoring_Value'}, inplace=True)
    
    df_compliance_count = df_combined.groupby(['Department', 'Compliance_Status']).size().unstack(fill_value=0)
    df_summary = df_summary.merge(df_compliance_count, on='Department', how='left').fillna(0)
    
    df_combined['RED_Alerts'] = df_combined['Compliance_Status'].apply(lambda x: 1 if '🔴 RED' in x else 0)
    df_car_count = df_combined.groupby('Department')['RED_Alerts'].sum().reset_index()
    df_car_count.rename(columns={'RED_Alerts': 'Total_RED_Alerts'}, inplace=True)
    
    df_summary = df_summary.merge(df_car_count, on='Department', how='left').fillna(0)
    
    return df_summary.sort_values(by='Total_RED_Alerts', ascending=False)

def simulate_compliance_alert(record_id, parameter, value):
    """RED Alert hone par Email alert bhejne ka simulation."""
    SENDER_EMAIL = "your_system@company.com" 
    RECEIVER_EMAIL = "ehs_manager@company.com" 

    subject = f"🔴 URGENT EHS ALERT: Non-Compliance Recorded"
    body = f"""
    Dear EHS Manager,

    A critical non-compliance event has been recorded by the system.
    
    --- RECORD DETAILS ---
    Record ID: {record_id}
    Parameter: {parameter}
    Measured Value: {value}
    Status: NON-COMPLIANT (🔴 RED)
    
    Please log in to the EHS Tracking System immediately to assign a Corrective Action Request (CAR).
    """
    msg = MIMEText(body)
    msg['Subject'] = subject
    msg['From'] = SENDER_EMAIL
    msg['To'] = RECEIVER_EMAIL
    
    print("\n--- SIMULATED EMAIL ALERT ---")
    print(f"TO: {RECEIVER_EMAIL}")
    print(f"SUBJECT: {subject}")
    # Using msg.as_string() to print the full email content
    print(msg.as_string())
    print("---------------------------\n")
    return True