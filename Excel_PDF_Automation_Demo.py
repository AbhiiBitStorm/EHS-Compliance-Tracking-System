# File Name: Excel_PDF_Automation_Demo.py

import pandas as pd
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
import os
import time

# --- CONFIGURATION (Settings) ---
MASTER_FILE = "Master_Entry_Data.xlsx"
OUTPUT_FOLDER = "Distributed_Data_Files"
PDF_REPORT_NAME = "Final_Consolidated_Report.pdf"
# Department List (Yeh woh column/values hain jinke hisaab se data split hoga)
DEPARTMENTS_TO_SPLIT = ['Sales', 'Finance', 'HR', 'IT'] 

# --- STEP 1: SETUP & DUMMY DATA CREATION ---
def setup_master_file():
    """Master Excel file banata hai agar maujood nahi hai."""
    if not os.path.exists(MASTER_FILE):
        data = {
            'ID': range(101, 111),
            'Department': ['Sales', 'Finance', 'HR', 'IT', 'Sales', 'Finance', 'HR', 'IT', 'Sales', 'Finance'],
            'Employee_Name': [f'Emp_{i}' for i in range(1, 11)],
            'Amount': [1000, 500, 200, 800, 1500, 750, 300, 900, 1200, 600],
            'Date': pd.to_datetime([f'2025-10-{i%3+1}' for i in range(10)]) # Random Dates
        }
        df_master = pd.DataFrame(data)
        df_master.to_excel(MASTER_FILE, index=False)
        print(f"✅ Setup: '{MASTER_FILE}' created with dummy data.")
    else:
        print(f"ℹ️ Setup: '{MASTER_FILE}' already exists. Using existing data.")


# --- STEP 2: DATA DISTRIBUTION (Master to 4 Sheets) ---
def distribute_data():
    """Master file se data padhta hai aur Department-wise split karke naye files mein save karta hai."""
    if not os.path.exists(OUTPUT_FOLDER):
        os.makedirs(OUTPUT_FOLDER)
    
    try:
        df_master = pd.read_excel(MASTER_FILE)
    except FileNotFoundError:
        print(f"❌ ERROR: Master file '{MASTER_FILE}' not found. Please check.")
        return False

    print("\n--- Starting Data Distribution ---")

    for dept in DEPARTMENTS_TO_SPLIT:
        # Filter: Specific Department ka data select karna
        df_filtered = df_master[df_master['Department'] == dept].copy() 
        
        # Save: Filtered data ko alag Excel file mein save karna
        output_path = os.path.join(OUTPUT_FOLDER, f"{dept}_Data.xlsx")
        df_filtered.to_excel(output_path, index=False)
        print(f"   -> {dept}: Saved {len(df_filtered)} records to '{output_path}'")
        
    print("✅ Distribution Complete.")
    return True


# --- STEP 3: CONSOLIDATION & PDF REPORT GENERATION ---
def generate_report():
    """Sabhi 5 sheets (Master + 4 Distributed) se data combine karke PDF report banata hai."""
    
    # 1. Data Consolidation (Wapas saare files ko combine karna)
    all_dataframes = []
    
    # a) 4 Distributed Sheets ka data load karna
    for dept in DEPARTMENTS_TO_SPLIT:
        file_path = os.path.join(OUTPUT_FOLDER, f"{dept}_Data.xlsx")
        if os.path.exists(file_path):
            df = pd.read_excel(file_path)
            all_dataframes.append(df)

    # b) Master Sheet ka data load karna
    try:
        df_master = pd.read_excel(MASTER_FILE)
        # Note: Master sheet ka data already distributed files mein included hai, 
        # isliye isse sirf report banane ke liye hi use karte hain, duplicate na ho isliye.
        all_dataframes.append(df_master.copy())
    except FileNotFoundError:
        print(f"❌ ERROR: Master file '{MASTER_FILE}' not found for consolidation.")
        return

    # Sabhi dataframes ko combine karke total data set banana
    df_combined = pd.concat(all_dataframes, ignore_index=True).drop_duplicates()
    
    # 2. Automated Report Logic (Report ke liye summary table banana)
    # Example: Har Department ka total amount calculate karna
    df_report_summary = df_combined.groupby('Department')['Amount'].sum().reset_index()
    df_report_summary.rename(columns={'Amount': 'Total_Amount_USD'}, inplace=True)
    
    print("\n--- Consolidated Report Summary ---")
    print(df_report_summary)


    # 3. PDF Generation (ReportLab use karke)
    doc = SimpleDocTemplate(PDF_REPORT_NAME, pagesize=letter)
    story = []
    styles = getSampleStyleSheet()
    
    # --- Report Header ---
    story.append(Paragraph("<h1>ApexReport: Consolidated Data Flow Summary</h1>", styles['Title']))
    story.append(Paragraph(f"<b>Generation Date:</b> {time.strftime('%Y-%m-%d %H:%M:%S')}", styles['Normal']))
    story.append(Paragraph("<br/>", styles['Normal']))
    
    # --- Summary Table (Data ko ReportLab Table format mein convert karna) ---
    report_data = [df_report_summary.columns.to_list()] + df_report_summary.values.tolist()
    
    table = Table(report_data)
    
    # Table Styling for professional look
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#003366')), # Dark Blue Header
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#F5F5F5')), # Light grey rows
        ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#CCCCCC')) # Light grey borders
    ]))
    
    story.append(Paragraph("<h2>Departmental Revenue Totals:</h2>", styles['h2']))
    story.append(table)
    
    # PDF ko final build karna
    doc.build(story)
    
    print(f"\n🎉 SUCCESS: Automated PDF Report saved as: '{PDF_REPORT_NAME}'")


# --- MAIN FUNCTION EXECUTION ---
if __name__ == "__main__":
    setup_master_file()
    
    # Agar data successfully distribute ho gaya, toh hi report banao
    if distribute_data():
        generate_report()