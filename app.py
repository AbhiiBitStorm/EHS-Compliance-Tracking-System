# app.py (FINAL UPDATED CODE)

import streamlit as st
import pandas as pd
import os
import io 
import plotly.express as px
import time
from db_manager import insert_new_record, get_all_master_data, get_compliance_limits, update_compliance_limit, add_car_action, get_all_car_actions, bulk_insert_records, get_audit_log, get_master_data_with_filters # Import fixed

from report_generator import generate_pdf_report, PDF_REPORT_NAME
from business_logic import DEPARTMENTS_TO_SPLIT, check_compliance_status, simulate_compliance_alert

# --- CONFIGURATION ---
st.set_page_config(layout="wide", page_title="EHS Tracker - Enterprise Grade Demo")
st.title("🌱 EHS Compliance Tracking System (Enterprise Grade Demo)")

# Default user for logging
current_user = st.sidebar.text_input("Current User ID (for logging)", value="User_A")
st.sidebar.markdown("---")


# Sidebar Navigation
st.sidebar.header("EHS System Modules")
selected_tab = st.sidebar.radio("Go to:", ["Data Entry (ZINP)", "Data View & Dashboard (ZVIEW)", "Report Generation (ZREP)", "Admin Panel (ZADM)"])

# --- Utility Functions ---

@st.cache_data 
def convert_df_to_excel(df):
    """DataFrame ko Excel (Bytes) mein convert karta hai for download."""
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='EHS_Master_Data')
    return output.getvalue()


# --- 1. DATA ENTRY & BULK IMPORT (ZINP) ---
if selected_tab == "Data Entry (ZINP)":
    st.header("New EHS Data Entry & Bulk Import")
    st.markdown("---")
    
    entry_mode = st.radio("Select Entry Mode:", ["Single Record Entry", "Bulk Excel Upload"])

    if entry_mode == "Single Record Entry":
        with st.form("new_data_entry_form"):
            col1, col2 = st.columns(2)
            
            with col1:
                department = st.selectbox("EHS Module / Category", DEPARTMENTS_TO_SPLIT)
                parameter = st.text_input("Parameter Name (e.g., pH, NOx, LTI Days Lost)")
                location = st.text_input("Location (e.g., New Delhi, Mumbai)")

            with col2:
                # User se input string/float le rahe hain
                value_str = st.text_input("Measured Value", value="0.00")
                try:
                    value = float(value_str)
                except ValueError:
                    value = -1 # Invalid value ke liye temporary set

                latitude = st.number_input("Latitude", value=28.61, step=0.01, format="%.4f")
                longitude = st.number_input("Longitude", value=77.20, step=0.01, format="%.4f")
                date_col = st.date_input("Monitoring / Incident Date")
            
            # ID generation ko form ke bahar rakha hai
            new_id = int(pd.Timestamp.now().timestamp() * 1000) 
            submitted = st.form_submit_button("Submit Data to Database (Save)")

            if submitted:
                # Correct validation for single entry
                if parameter and value >= 0 and location and value != -1: 
                    record = {
                        'ID': new_id, 'Department': department, 'Parameter': parameter, 'Value': value,
                        'Location': location, 'Latitude': latitude, 'Longitude': longitude,
                        # Date ko string format mein store karna
                        'Date': date_col.strftime('%Y-%m-%d'), 'Entered_By': current_user
                    }
                    
                    if insert_new_record(record, current_user):
                        st.success(f"✅ Record for **{department}** submitted successfully!")
                        df_check = pd.DataFrame([record])
                        df_checked = check_compliance_status(df_check)
                        
                        if df_checked.iloc[0]['Compliance_Status'] == '🔴 RED (Non-Compliant)':
                            st.error("🚨 CRITICAL ALERT: Non-Compliance detected!")
                            simulate_compliance_alert(new_id, parameter, value)
                    else:
                        st.error("❌ Failed to save record to the database.")
                else:
                    st.warning("Please fill in all the required fields correctly, especially **Measured Value**.")

    elif entry_mode == "Bulk Excel Upload":
        st.subheader("Bulk Data Import Utility")
        uploaded_file = st.file_uploader("Upload Excel File (.xlsx)", type=['xlsx'], help="File must contain columns: ID, Department, Parameter, Value, Location, Latitude, Longitude, Date.")
        
        if uploaded_file is not None:
            try:
                # Excel file ko read karna
                df_bulk = pd.read_excel(uploaded_file)
                
                # Mandatory columns check karna
                required_cols = ['Department', 'Parameter', 'Value', 'Location', 'Latitude', 'Longitude', 'Date']
                if not all(col in df_bulk.columns for col in required_cols):
                    st.error(f"❌ Excel file mein ye columns hone chahiye: {', '.join(required_cols)}")
                    st.stop()
                    
                st.write("Uploaded Data Preview:")
                st.dataframe(df_bulk.head())
                
                if st.button(f"Confirm & Insert {len(df_bulk)} Records"):
                    # ID ko unique banane ke liye timestamp use karna
                    start_id = int(time.time() * 1000)
                    df_bulk['ID'] = range(start_id, start_id + len(df_bulk))
                    df_bulk['Entered_By'] = current_user
                    
                    # Data type ki cleaning
                    df_bulk['Date'] = pd.to_datetime(df_bulk['Date'], errors='coerce').dt.strftime('%Y-%m-%d').fillna('')
                    df_bulk = df_bulk.dropna(subset=['Date']) # Invalid dates ko remove karna
                    
                    if bulk_insert_records(df_bulk, current_user):
                        st.success(f"✅ {len(df_bulk)} records successfully imported and logged!")
                    else:
                        st.error("❌ Bulk import failed. Check file format or log.")
            except Exception as e:
                st.error(f"Error reading file: {e}")


# --- 3. DATA VIEW & DASHBOARD (ZVIEW) ---
elif selected_tab == "Data View & Dashboard (ZVIEW)":
    st.header("Master EHS Data View & Live Dashboard")
    st.markdown("---")
    
    # --- Drill-Down Filters ---
    st.subheader("Data Filters (Drill Down)")
    # get_all_master_data() se sabhi data lena
    df_temp = get_all_master_data() 
    unique_locations = sorted(df_temp['Location'].unique().tolist()) if not df_temp.empty else []

    col_filt1, col_filt2 = st.columns(2)
    with col_filt1:
        selected_dept = st.selectbox("Filter by Department:", ["ALL"] + DEPARTMENTS_TO_SPLIT)
    with col_filt2:
        selected_loc = st.selectbox("Filter by Location:", ["ALL"] + unique_locations)

    # Fetch data based on filters using db_manager function
    dept_filter = selected_dept if selected_dept != "ALL" else None
    loc_filter = selected_loc if selected_loc != "ALL" else None
    
    # Updated: Calling the filtered function from db_manager
    df_data = get_master_data_with_filters(department=dept_filter, location=loc_filter)

    if not df_data.empty:
        # Compliance check yahan UI mein karna
        df_data_with_compliance = check_compliance_status(df_data.copy())
        
        st.subheader(f"Total Records Displayed: {len(df_data_with_compliance)}")

        # --- Dashboard Layout (Attractive) ---
        col_dash1, col_dash2 = st.columns(2)

        # 1. Compliance Status Distribution (Pie Chart)
        with col_dash1:
            compliance_counts = df_data_with_compliance['Compliance_Status'].value_counts().reset_index()
            compliance_counts.columns = ['Status', 'Count']
            fig_pie = px.pie(compliance_counts, values='Count', names='Status', title='Compliance Status Distribution', 
                             color='Status', 
                             color_discrete_map={'🔴 RED (Non-Compliant)': 'red', '🟡 YELLOW (Near Limit)': 'gold', '🟢 GREEN (Compliant)': 'green', '🟠 AMBER (Below Min Limit)': 'orange'})
            st.plotly_chart(fig_pie, use_container_width=True)

        # 2. Geospatial Mapping (Non-Compliant Hotspots)
        with col_dash2:
            df_map = df_data_with_compliance[df_data_with_compliance['Compliance_Status'].str.contains('RED|AMBER|YELLOW')].copy()
            
            if not df_map.empty:
                # Plotly Scatter Mapbox for better visual
                fig_map = px.scatter_mapbox(df_map, lat="Latitude", lon="Longitude", 
                                            color="Compliance_Status", size="Value", 
                                            color_discrete_map={'🔴 RED (Non-Compliant)': 'red', '🟡 YELLOW (Near Limit)': 'gold', '🟠 AMBER (Below Min Limit)': 'orange'},
                                            zoom=4, height=400,
                                            mapbox_style="carto-positron",
                                            hover_data=['Parameter', 'Value', 'Location'])
                fig_map.update_layout(title="Non-Compliant Hotspots")
                st.plotly_chart(fig_map, use_container_width=True)
            else:
                st.info("No RED/AMBER/YELLOW alerts to map for selected filters.")

        st.markdown("### Detailed Record List (Filtered)")
        
        # --- Excel Download Button ---
        excel_data = convert_df_to_excel(df_data_with_compliance)
        st.download_button(
            label="⬇️ Download All Data as Excel (Filtered Extract)",
            data=excel_data,
            # File name mein spaces aur special chars se bachne ke liye replace use kiya hai
            file_name=f'EHS_Extract_{str(dept_filter).replace(" ", "_")}_{str(loc_filter).replace(" ", "_")}.xlsx',
            mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        st.markdown("<br>", unsafe_allow_html=True)
        
        st.dataframe(df_data_with_compliance, use_container_width=True)
        
    else:
        st.info("No data found for the selected filters.")


# --- 4. REPORT GENERATION (ZREP) ---
elif selected_tab == "Report Generation (ZREP)":
    st.header("Generate Official EHS Compliance Report")
    st.markdown("---")
    st.info("Click the button to generate the latest PDF report from **all** live EHS data.")
    
    if st.button("Execute Report (Generate PDF)"):
        # Ensure the PDF generation path is accessible
        if os.path.exists(PDF_REPORT_NAME):
            os.remove(PDF_REPORT_NAME) # Old report ko delete kiya
            
        with st.spinner('Generating report from live EHS data...'):
            generate_pdf_report()
            
            if os.path.exists(PDF_REPORT_NAME):
                with open(PDF_REPORT_NAME, "rb") as file:
                    st.download_button(
                        label="⬇️ Download Generated PDF",
                        data=file,
                        file_name=PDF_REPORT_NAME,
                        mime="application/pdf"
                    )
                st.success(f"EHS Report successfully generated and is ready for download: {PDF_REPORT_NAME}")
            else:
                st.error("Report generation failed. Please check the backend script.")
                
    st.markdown("---")
    st.header("Current Corrective Actions (CARs)")
    df_car = get_all_car_actions()
    if not df_car.empty:
        st.dataframe(df_car, use_container_width=True)
    else:
        st.info("No Corrective Action Requests (CARs) logged yet.")


# --- 5. ADMIN PANEL (ZADM) ---
elif selected_tab == "Admin Panel (ZADM)":
    st.header("Admin & Maintenance Panel")
    st.markdown("---")
    
    # --- DUMMY ROLE CHECK (SAP-style security simulation) ---
    st.sidebar.markdown("### Authorization")
    user_role_admin = st.sidebar.text_input("Enter User Role (Admin/User)", value="User", key='admin_role_check')
    
    if user_role_admin.lower() != 'admin':
        st.error("❌ Access Denied: Only users with 'Admin' role can access this panel.")
        st.stop()
        
    st.success("✅ Admin Access Granted.")
    
    tab_limits, tab_car, tab_audit = st.tabs(["Compliance Limits", "Log CAR", "Audit Trail"])

    with tab_limits:
        st.subheader("1. Compliance Limits Master Data (Dynamic)")
        df_limits = get_compliance_limits()
        st.dataframe(df_limits, use_container_width=True)
        
        st.markdown("---")
        st.subheader("2. Update Specific Parameter Limit")
        
        with st.form("limit_update_form"):
            if df_limits.empty:
                st.warning("No limits found in DB. Run 'python main.py setup' first.")
                st.stop()
                
            param_to_update = st.selectbox("Parameter to Update", df_limits['Parameter'].tolist())
            
            # Use iloc[0] to get the scalar value
            current_min = float(df_limits[df_limits['Parameter'] == param_to_update]['Min_Limit'].iloc[0])
            current_max = float(df_limits[df_limits['Parameter'] == param_to_update]['Max_Limit'].iloc[0])
            
            col_min, col_max = st.columns(2)
            with col_min:
                # Use current values as default
                new_min = st.number_input("New Minimum Limit", value=current_min, step=0.1, key='new_min')
            with col_max:
                new_max = st.number_input("New Maximum Limit", value=current_max, step=0.1, key='new_max')
                
            limit_submitted = st.form_submit_button("Update Limit in DB")
            
            if limit_submitted:
                if new_min < new_max: # Basic limit check
                    if update_compliance_limit(param_to_update, new_min, new_max, current_user):
                        st.success(f"✅ Limit for **{param_to_update}** updated successfully!")
                        st.rerun()
                    else:
                        st.error("❌ Failed to update limit.")
                else:
                     st.error("❌ Minimum Limit cannot be greater than or equal to Maximum Limit.")

                    
    with tab_car:
        st.subheader("3. Log Corrective Action Request (CAR)")
        # Non-compliant records nikalna
        df_all_data = get_master_data_with_filters()
        df_pending_alerts = check_compliance_status(df_all_data).query("`Compliance_Status` == '🔴 RED (Non-Compliant)'")

        if not df_pending_alerts.empty:
             st.info(f"🚨 Found {len(df_pending_alerts)} unaddressed RED alerts. Log CAR based on their IDs.")
             st.dataframe(df_pending_alerts[['ID', 'Parameter', 'Location', 'Value', 'Date']].head(5), use_container_width=True)

        with st.form("car_log_form"):
            record_id_str = st.text_input("Record ID (must be from the master_data table)", help="The specific record ID that is non-compliant.")
            assigned_to = st.text_input("Assigned To (Engineer/Team Lead)")
            action_desc = st.text_area("Action Taken / Description")
            
            car_submitted = st.form_submit_button("Log New CAR")
            
            if car_submitted:
                # Validation: Record ID must be a valid ID present in the RED alerts list
                try:
                    record_id = int(record_id_str)
                    if record_id not in df_pending_alerts['ID'].tolist():
                         st.warning(f"Warning: Record ID {record_id} is not currently a RED alert or not found. Logging anyway, but please verify.")
                         # If you want to strictly prevent logging for non-RED records, uncomment the line below:
                         # st.error(f"❌ Record ID {record_id} is not a valid pending RED alert ID.")
                         # st.stop()
                except ValueError:
                    st.error("❌ Record ID must be a valid number.")
                    st.stop()
                    
                if assigned_to and action_desc:
                    car_data = {
                        'CAR_ID': int(pd.Timestamp.now().timestamp() * 1000),
                        'Record_ID': record_id,
                        'Date_Raised': time.strftime('%Y-%m-%d'),
                        'Assigned_To': assigned_to,
                        'Status': 'Open',
                        'Action_Description': action_desc
                    }
                    if add_car_action(car_data, current_user):
                        st.success(f"✅ CAR for Record ID {record_id} logged successfully!")
                    else:
                        st.error("❌ Failed to log CAR.")
                else:
                    st.warning("Please fill all CAR details correctly.")

    with tab_audit:
        st.subheader("4. System and User Audit Log")
        st.info("Every major action (Data Entry, Limit Update, CAR) is logged here.")
        df_audit = get_audit_log(limit=200)
        st.dataframe(df_audit, use_container_width=True)