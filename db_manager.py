# db_manager.py (FINAL UPDATED CODE)

from sqlalchemy import create_engine, text
import pandas as pd
import time
import json
import numpy as np

# --- CONFIGURATION (Database Settings) ---
DATABASE_NAME = "enterprise_data.db"
ENGINE = create_engine(f"sqlite:///{DATABASE_NAME}")

# Dummy coordinates (India-centric locations)
LOCATIONS = {
    'Plant_A': {'lat': 28.6139, 'lon': 77.2090, 'Location': 'New Delhi'}, # Delhi
    'Plant_B': {'lat': 19.0760, 'lon': 72.8777, 'Location': 'Mumbai'}, # Mumbai
    'Plant_C': {'lat': 12.9716, 'lon': 77.5946, 'Location': 'Bengaluru'} # Bengaluru
}

def setup_database_and_load_data():
    """Database banata hai aur fresh EHS data, Limits, CAR, aur Audit tables load karta hai."""
    
    # 1. Master EHS Data (Dummy with Coordinates)
    df_master_list = []
    for i in range(1, 21):
        plant_key = f'Plant_{chr(65 + i % 3)}' # A, B, C repeat
        dept_key = ['Air_Emissions', 'Water_Treatment', 'Safety_Incidents', 'Waste_Management'][i % 4]
        
        record = {
            'ID': 200 + i,
            'Department': dept_key,
            'Parameter': ['SOx (ppm)', 'pH Level', 'NOx (ppm)', 'Qty (Tons)'][i % 4],
            # Value intentionally set some non-compliant values
            'Value': np.random.uniform(low=20, high=40) if dept_key == 'Air_Emissions' and i % 5 == 0 else np.random.uniform(low=5, high=100),
            'Latitude': LOCATIONS[plant_key]['lat'] + np.random.uniform(-0.01, 0.01),
            'Longitude': LOCATIONS[plant_key]['lon'] + np.random.uniform(-0.01, 0.01),
            'Location': LOCATIONS[plant_key]['Location'],
            'Date': pd.to_datetime(f'2025-10-{i%15+1}').strftime('%Y-%m-%d'),
            'Entered_By': ['Admin', 'User_A', 'User_B'][i % 3]
        }
        df_master_list.append(record)
    df_master = pd.DataFrame(df_master_list)

    # 2. Compliance Limits Master Data (Dummy)
    limits_data = {
        'Parameter': ['SOx (ppm)', 'pH Level', 'NOx (ppm)', 'Severity Score', 'TSS (mg/L)', 'BOD (mg/L)'],
        'Dept': ['Air_Emissions', 'Water_Treatment', 'Air_Emissions', 'Safety_Incidents', 'Water_Treatment', 'Water_Treatment'],
        'Min_Limit': [0.0, 6.5, 0.0, 0.0, 0.0, 0.0],
        'Max_Limit': [30.0, 8.5, 60.0, 5.0, 100.0, 50.0]
    }
    df_limits = pd.DataFrame(limits_data)

    # 3. CAR Actions Table (Empty to start)
    df_car = pd.DataFrame(columns=['CAR_ID', 'Record_ID', 'Date_Raised', 'Assigned_To', 'Status', 'Action_Description'])
    
    # 4. Audit Log Table (Empty to start)
    df_audit = pd.DataFrame(columns=['Timestamp', 'User', 'Action', 'Details'])

    try:
        # Tables ko DB mein load karna (if_exists='replace' ensures fresh start)
        df_master.to_sql('master_data', ENGINE, if_exists='replace', index=False)
        df_limits.to_sql('limits_master', ENGINE, if_exists='replace', index=False)
        df_car.to_sql('car_actions', ENGINE, if_exists='replace', index=False)
        df_audit.to_sql('audit_log', ENGINE, if_exists='replace', index=False)
        print(f"✅ DB Setup: All EHS tables (Master, Limits, CAR, Audit) successfully initialized.")
    except Exception as e:
        print(f"❌ DB Error during load: {e}")

def get_master_data_with_filters(department=None, location=None):
    """Saara master data database se nikalta hai, optional filters ke saath (Drill-Down)."""
    base_query = "SELECT * FROM master_data"
    conditions = []
    params = {}
    
    if department:
        conditions.append("Department = :dept")
        params['dept'] = department
    if location:
        conditions.append("Location = :loc")
        params['loc'] = location
        
    if conditions:
        base_query += " WHERE " + " AND ".join(conditions)
        
    try:
        with ENGINE.connect() as connection:
            # Note: read_sql supports parameterized queries directly using text() or string formatting
            df = pd.read_sql(text(base_query), connection, params=params)
            return df
    except Exception as e:
        # print(f"❌ DB Error during filtered fetch: {e}") 
        return pd.DataFrame()

def get_all_master_data():
    """Saara master data database se nikalta hai (unfiltered)."""
    return get_master_data_with_filters()

def insert_new_record(record_dict, user):
    """Database mein ek naya record daalta hai aur Audit Log karta hai."""
    # Ensure Value is correctly typed before insertion
    if 'Value' in record_dict:
        try:
            record_dict['Value'] = float(record_dict['Value'])
        except (ValueError, TypeError):
            print("❌ Invalid value type for insertion.")
            return False
            
    df_new = pd.DataFrame([record_dict])
    try:
        df_new.to_sql('master_data', ENGINE, if_exists='append', index=False)
        log_audit(user, "DATA_ENTRY", json.dumps(record_dict))
        return True
    except Exception as e:
        # print(f"❌ DB Error during insert: {e}") 
        return False

def bulk_insert_records(df, user):
    """DataFrame ko master_data table mein bulk insert karta hai."""
    try:
        # Clean data for DB (ensure correct types)
        # Force numeric types, errors='coerce' turns invalid to NaN, which SQLite handles better
        df['ID'] = pd.to_numeric(df['ID'], errors='coerce').astype('Int64')
        df['Value'] = pd.to_numeric(df['Value'], errors='coerce')
        
        df.to_sql('master_data', ENGINE, if_exists='append', index=False)
        log_audit(user, "BULK_IMPORT", f"{len(df)} records added.")
        return True
    except Exception as e:
        # print(f"❌ DB Error during bulk insert: {e}") 
        return False


def get_compliance_limits():
    """Limits Master table se compliance limits nikalta hai."""
    try:
        with ENGINE.connect() as connection:
            df = pd.read_sql(text("SELECT * FROM limits_master"), connection)
            return df
    except Exception:
        return pd.DataFrame()

def update_compliance_limit(param, min_limit, max_limit, user):
    """Specific parameter ki limits ko update karta hai aur Audit Log karta hai."""
    try:
        with ENGINE.connect() as connection:
            # Use parameterized query to prevent SQL injection
            connection.execute(text("""
                UPDATE limits_master SET Min_Limit = :min_l, Max_Limit = :max_l
                WHERE Parameter = :param
            """), {"min_l": min_limit, "max_l": max_limit, "param": param})
            connection.commit()
        log_audit(user, "LIMIT_UPDATE", f"Parameter: {param}, New Limits: Min={min_limit}, Max={max_limit}")
        return True
    except Exception as e:
        # print(f"❌ DB Error during limit update: {e}") 
        return False
        
def log_audit(user, action, details):
    """Audit Trail table mein entry karta hai."""
    timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
    df_audit_new = pd.DataFrame([{
        'Timestamp': timestamp,
        'User': user,
        'Action': action,
        'Details': details
    }])
    try:
        df_audit_new.to_sql('audit_log', ENGINE, if_exists='append', index=False)
    except Exception as e:
        # print(f"❌ Audit Log failed: {e}") 
        pass

def get_audit_log(limit=100):
    """Latest Audit Log entries nikalta hai."""
    try:
        with ENGINE.connect() as connection:
            # Use parameterized query for limit
            query = text(f"SELECT * FROM audit_log ORDER BY Timestamp DESC LIMIT :limit_val")
            df = pd.read_sql(query, connection, params={"limit_val": limit})
            return df
    except Exception:
        return pd.DataFrame()
        
def add_car_action(car_data, user):
    """Corrective Action Request (CAR) record DB mein daalta hai aur Audit Log karta hai."""
    df_car = pd.DataFrame([car_data])
    try:
        df_car.to_sql('car_actions', ENGINE, if_exists='append', index=False)
        log_audit(user, "CAR_RAISED", f"CAR ID: {car_data['CAR_ID']}, Record ID: {car_data['Record_ID']}, Assigned To: {car_data['Assigned_To']}")
        return True
    except Exception:
        return False

def get_all_car_actions():
    """Saare CAR actions nikalta hai."""
    try:
        with ENGINE.connect() as connection:
            df = pd.read_sql(text("SELECT * FROM car_actions ORDER BY Date_Raised DESC"), connection)
            return df
    except Exception:
        return pd.DataFrame()