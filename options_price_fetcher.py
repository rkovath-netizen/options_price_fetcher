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

        # --- STEP 1: Find the internal numeric instrument_key ---
        search_url = "https://api.upstox.com/v2/instruments/search"
        formatted_expiry = expiry_date.strftime("%Y-%m-%d")
        
        # Upstox search expects a query like "NIFTY 24500"
        search_params = {
            "query": f"{symbol} {int(strike_price)}",
            "segments": "NSE_FO,BSE_FO",
            "instrument_types": opt_type,
            "expiry": formatted_expiry
        }
        
        with st.spinner("Resolving instrument key..."):
            search_res = requests.get(search_url, params=search_params, headers=headers)
            
        if search_res.status_code != 200:
            st.error(f"Failed to search for instrument. API Error: {search_res.status_code}")
            st.stop()
            
        search_data = search_res.json()
        
        # Check if Upstox found the exact contract
        if not search_data.get('data'):
            st.error(f"Could not find an active {symbol} {int(strike_price)} {opt_type} contract expiring on {formatted_expiry}. The contract may be fully expired and purged from the search index.")
            st.stop()
            
        # Extract the exact internal key (e.g., 'NSE_FO|51059')
        instrument_key = search_data['data'][0]['instrument_key']
        trading_symbol = search_data['data'][0]['trading_symbol']
        
        target_datetime = f"{candle_date.strftime('%Y-%m-%d')} {candle_time.strftime('%H:%M')}"
        st.info(f"**Found Contract:** `{trading_symbol}`\n\n**Internal Key:** `{instrument_key}`")
        
        # --- STEP 2: Fetch the Historical OHLC Data ---
        # Note: Upstox restricts intraday historical data depending on the contract's age.
        history_url = f"https://api.upstox.com/v2/historical-candle/intraday/{instrument_key}/1minute"
        
        with st.spinner("Fetching OHLC data..."):
            response = requests.get(history_url, headers=headers)
            
            if response.status_code == 200:
                data = response.json()
                
                if 'data' in data and 'candles' in data['data']:
                    candles = data['data']['candles']
                    
                    if not candles:
                        st.warning("API returned no data. The contract data might be outside the intraday historical limit.")
                    else:
                        df = pd.DataFrame(candles, columns=['Timestamp', 'Open', 'High', 'Low', 'Close', 'Volume', 'OI'])
                        # Upstox returns ISO timestamps; format them to match our target
                        df['Timestamp'] = pd.to_datetime(df['Timestamp']).dt.strftime("%Y-%m-%d %H:%M")
                        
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
            else:
                st.error(f"API Error fetching data: {response.status_code}")
                st.write(response.json())
                
    except KeyError:
        st.error("🚨 **Configuration Error:** `UPSTOX_TOKEN` is missing from Streamlit Secrets.")
    except Exception as e:
        st.error(f"An error occurred: {str(e)}")
        st.error(f"An error occurred: {str(e)}")
