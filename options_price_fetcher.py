import streamlit as st
import requests
import pandas as pd
from datetime import datetime

st.set_page_config(page_title="Options OHLC Fetcher", layout="centered")
st.title("📈 Options OHLC Price Fetcher")
st.markdown("Fetch specific 1-minute candle data for active option contracts via Upstox.")
st.caption("Dashboard for Ramkumar Kovath")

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

if submitted:
    try:
        token = st.secrets["UPSTOX_TOKEN"]
        
        headers = {
            'Accept': 'application/json',
            'Authorization': f'Bearer {token}'
        }

        # --- STEP 1: Find the exact instrument_key using the Search API ---
        search_url = "https://api.upstox.com/v2/instruments/search"
        formatted_expiry = expiry_date.strftime("%Y-%m-%d")
        
        # Upstox search works best with queries like "NIFTY 24500" + filters
        search_params = {
            "query": f"{symbol} {int(strike_price)}",
            "segments": "NSE_FO,BSE_FO",
            "instrument_types": opt_type,
            "expiry": formatted_expiry
        }
        
        with st.spinner("Resolving precise instrument key..."):
            search_res = requests.get(search_url, params=search_params, headers=headers)
            
        if search_res.status_code != 200:
            st.error(f"Failed to search for instrument. API Error: {search_res.status_code}")
            st.stop()
            
        search_data = search_res.json()
        
        if not search_data.get('data'):
            st.error(f"Could not find an active {symbol} {int(strike_price)} {opt_type} contract expiring on {formatted_expiry}. Ensure the contract is active or recently expired.")
            st.stop()
            
        # Extract the guaranteed correct instrument key
        instrument_key = search_data['data'][0]['instrument_key']
        trading_symbol = search_data['data'][0]['trading_symbol']
        
        target_datetime = f"{candle_date.strftime('%Y-%m-%d')} {candle_time.strftime('%H:%M')}"
        st.info(f"**Found Contract:** `{trading_symbol}`\n\n**Verified Key:** `{instrument_key}`")
        
        # --- STEP 2: Fetch Intraday OHLC Data using V3 API ---
        # The V3 endpoint structure: /v3/historical-candle/intraday/{instrument_key}/minutes/1
        history_url = f"https://api.upstox.com/v3/historical-candle/intraday/{instrument_key}/minutes/1"
        
        with st.spinner("Fetching OHLC data..."):
            response = requests.get(history_url, headers=headers)
            
            if response.status_code == 200:
                data = response.json()
                
                # Upstox V3 historical response structure check
                if 'data' in data and 'candles' in data['data']:
                    candles = data['data']['candles']
                    
                    if not candles:
                        st.warning("API returned no data. The contract data might be outside the intraday historical limit.")
                    else:
                        # V3 candle format: [timestamp, open, high, low, close, volume, open interest]
                        df = pd.DataFrame(candles, columns=['Timestamp', 'Open', 'High', 'Low', 'Close', 'Volume', 'OI'])
                        
                        # Convert Upstox ISO timestamps to standard local format for matching
                        # Example Upstox timestamp: 2026-07-03T10:15:00+05:30
                        df['Timestamp'] = pd.to_datetime(df['Timestamp']).dt.tz_convert('Asia/Kolkata').dt.strftime("%Y-%m-%d %H:%M")
                        
                        target_candle = df[df['Timestamp'] == target_datetime]
                        
                        if not target_candle.empty:
                            st.success("Match Found!")
                            st.dataframe(target_candle, use_container_width=True, hide_index=True)
                        else:
                            st.warning(f"No trades occurred at {target_datetime}, or market was closed.")
                            with st.expander("Show all available candles to verify"):
                                st.dataframe(df.head(50))
                else:
                    st.error("Unexpected API response structure.")
                    st.json(data)
            else:
                st.error(f"API Error fetching historical data: {response.status_code}")
                st.write(response.json())
                
    except KeyError:
        st.error("🚨 **Configuration Error:** `UPSTOX_TOKEN` is missing from Streamlit Secrets.")
    except Exception as e:
        st.error(f"An error occurred: {str(e)}")
