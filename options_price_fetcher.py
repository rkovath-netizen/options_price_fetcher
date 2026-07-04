import streamlit as st
import requests
import pandas as pd
from datetime import datetime

# --- Page Config ---
st.set_page_config(page_title="Options OHLC Fetcher", layout="centered")
st.title("📈 Options OHLC Price Fetcher")
st.markdown("Fetch specific 1-minute candle data for expired or active option contracts.")
st.caption("Dashboard for Ramkumar Kovath")

# --- Input Form ---
with st.form("ohlc_form"):
    col1, col2 = st.columns(2)
    
    with col1:
        symbol = st.text_input("Index/Stock Symbol", value="NIFTY", help="e.g., NIFTY, BANKNIFTY").upper()
        strike_price = st.number_input("Strike Price", value=24500, step=50)
        candle_date = st.date_input("Target Candle Date")
        
    with col2:
        opt_type = st.selectbox("Option Type", options=["CE", "PE"])
        expiry_date = st.date_input("Contract Expiry Date")
        candle_time = st.time_input("Target Candle Time", value=datetime.strptime("10:15", "%H:%M").time())
        
    submitted = st.form_submit_button("Fetch OHLC Data")

# --- Processing ---
if submitted:
    try:
        # 1. Fetch Token from Streamlit Secrets
        token = st.secrets["UPSTOX_TOKEN"]
        
        # 2. Format the Instrument Key (Upstox format: NSE_FO|NIFTY24JUL24500CE)
        formatted_expiry = expiry_date.strftime("%y%b").upper()
        instrument_key = f"NSE_FO|{symbol}{formatted_expiry}{int(strike_price)}{opt_type}"
        
        # Combine date and time for filtering
        target_datetime = f"{candle_date.strftime('%Y-%m-%d')} {candle_time.strftime('%H:%M')}"
        
        st.info(f"**Searching for Instrument:** `{instrument_key}` at `{target_datetime}`")
        
        # 3. API Request
        url = f"https://api.upstox.com/v2/historical-candle/intraday/{instrument_key}/1minute"
        headers = {
            'Accept': 'application/json',
            'Authorization': f'Bearer {token}'
        }
        
        with st.spinner("Fetching data from Upstox..."):
            response = requests.get(url, headers=headers)
            
            if response.status_code == 200:
                data = response.json()
                
                if 'data' in data and 'candles' in data['data']:
                    candles = data['data']['candles']
                    
                    if not candles:
                        st.warning("API returned no data. The contract might be too old or the instrument key format is incorrect for this specific contract.")
                    else:
                        # Convert to DataFrame
                        df = pd.DataFrame(candles, columns=['Timestamp', 'Open', 'High', 'Low', 'Close', 'Volume', 'OI'])
                        
                        # Format timestamps
                        df['Timestamp'] = pd.to_datetime(df['Timestamp']).dt.strftime("%Y-%m-%d %H:%M")
                        
                        # Filter for exact user time
                        target_candle = df[df['Timestamp'] == target_datetime]
                        
                        if not target_candle.empty:
                            st.success("Match Found!")
                            st.dataframe(target_candle, use_container_width=True, hide_index=True)
                        else:
                            st.warning(f"No trades occurred at {target_datetime}, or the market was closed.")
                            
                            with st.expander("Show all available candles for this day to verify"):
                                st.dataframe(df.head(50))
                else:
                    st.error("Unexpected API response structure.")
                    st.json(data)
            else:
                st.error(f"API Error: {response.status_code}")
                st.write(response.text)
                
    except KeyError:
        st.error("🚨 **Configuration Error:** `UPSTOX_TOKEN` is missing from Streamlit Secrets.")
    except Exception as e:
        st.error(f"An error occurred: {str(e)}")