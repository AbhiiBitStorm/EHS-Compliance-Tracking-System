# main.py (CONFIRMED CODE)

import sys
from report_generator import generate_pdf_report
from db_manager import setup_database_and_load_data, get_audit_log
import pandas as pd

def run_ehs_transaction(action):
    """Action ke hisaab se function chalta hai."""
    if action == 'setup':
        print("--- Running EHS Setup Transaction: Load Initial Data ---")
        setup_database_and_load_data()
        
    elif action == 'report':
        print("--- Running EHS Report Transaction: Generate Compliance PDF ---")
        generate_pdf_report()
    
    elif action == 'audit':
        print("--- Running Audit Log Transaction: Display Latest 50 Events ---")
        df_audit = get_audit_log(limit=50)
        if not df_audit.empty:
            # Use to_markdown for cleaner terminal output display
            print(df_audit.to_markdown(index=False)) 
        else:
            print("No audit events found.")
        
    else:
        print("Usage: python main.py [setup|report|audit]")
        print("   'setup'  : Loads Dummy EHS Master Data and Limits into Database (MUST RUN FIRST).")
        print("   'report' : Generates the Consolidated EHS PDF report from the Database.")
        print("   'audit'  : Displays the latest system/user actions.")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        run_ehs_transaction(sys.argv[1])
    else:
        run_ehs_transaction(None)