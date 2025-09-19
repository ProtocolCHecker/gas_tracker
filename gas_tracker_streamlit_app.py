
import streamlit as st
import requests
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta
import time
import os

# Page configuration
st.set_page_config(
    page_title="Ethereum Gas Price Tracker",
    page_icon="⛽",
    layout="wide"
)

def fetch_dune_query(query_id, api_key):
    """Fetch results from a Dune query"""
    headers = {
        'X-Dune-API-Key': api_key,
        'Content-Type': 'application/json'
    }
    
    # Execute the query
    execute_url = f"https://api.dune.com/api/v1/query/{query_id}/execute"
    response = requests.post(execute_url, headers=headers)
    
    if response.status_code != 200:
        raise Exception(f"Failed to execute query: {response.text}")
    
    execution_id = response.json()['execution_id']
    
    # Poll for results
    results_url = f"https://api.dune.com/api/v1/execution/{execution_id}/results"
    
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    attempts = 0
    max_attempts = 60  # 2 minutes timeout
    
    while attempts < max_attempts:
        response = requests.get(results_url, headers=headers)
        if response.status_code == 200:
            data = response.json()
            if data['state'] == 'QUERY_STATE_COMPLETED':
                progress_bar.progress(100)
                status_text.success("Query completed successfully!")
                time.sleep(0.5)
                progress_bar.empty()
                status_text.empty()
                return pd.DataFrame(data['result']['rows'])
            elif data['state'] == 'QUERY_STATE_FAILED':
                raise Exception(f"Query failed: {data.get('error', 'Unknown error')}")
        
        progress_bar.progress(min(attempts * 100 // max_attempts, 95))
        status_text.text(f"Fetching data... ({attempts * 2}s)")
        time.sleep(2)
        attempts += 1
    
    raise Exception("Query timeout - please try again")

def filter_data_by_timeframe(df, timeframe):
    """Filter dataframe by timeframe"""
    df['time'] = pd.to_datetime(df['time'])
    now = pd.Timestamp.now(tz='UTC')
    
    if timeframe == "1D":
        cutoff = now - timedelta(days=1)
    elif timeframe == "7D":
        cutoff = now - timedelta(days=7)
    elif timeframe == "14D":
        cutoff = now - timedelta(days=14)
    elif timeframe == "1M":
        cutoff = now - timedelta(days=30)
    else:  # 1Y
        cutoff = now - timedelta(days=365)
    
    return df[df['time'] >= cutoff].copy()

def create_gas_price_chart(df, title="Ethereum Gas Prices"):
    """Create interactive gas price chart"""
    fig = go.Figure()
    
    # Add median gas price
    fig.add_trace(
        go.Scatter(
            x=df['time'],
            y=df['median_gas_price'],
            mode='lines',
            name='Median Gas Price',
            line=dict(color='#1f77b4', width=2),
            hovertemplate='<b>%{fullData.name}</b><br>' +
                         'Time: %{x}<br>' +
                         'Price: %{y:.2f} Gwei<extra></extra>'
        )
    )
    
    # Add min gas price for context
    fig.add_trace(
        go.Scatter(
            x=df['time'],
            y=df['min_gas_price'],
            mode='lines',
            name='Min Gas Price',
            line=dict(color='#2ca02c', width=1, dash='dot'),
            opacity=0.7,
            hovertemplate='<b>%{fullData.name}</b><br>' +
                         'Time: %{x}<br>' +
                         'Price: %{y:.2f} Gwei<extra></extra>'
        )
    )
    
    fig.update_layout(
        title=dict(
            text=title,
            x=0.5,
            font=dict(size=24, color='#1f1f1f')
        ),
        xaxis_title="Time",
        yaxis_title="Gas Price (Gwei)",
        hovermode='x unified',
        template='plotly_white',
        height=600,
        xaxis=dict(
            rangeslider=dict(visible=True),
            type="date"
        ),
        yaxis=dict(
            gridcolor='rgba(128,128,128,0.2)',
            gridwidth=1
        ),
        legend=dict(
            yanchor="top",
            y=0.99,
            xanchor="left",
            x=0.01,
            bgcolor="rgba(255,255,255,0.8)",
            bordercolor="rgba(128,128,128,0.5)",
            borderwidth=1
        )
    )
    
    return fig

def main():
    st.title("⛽ Ethereum Gas Price Tracker")
    st.markdown("Track Ethereum gas prices with interactive charts and custom time ranges")
    
    # Sidebar for API key and controls
    with st.sidebar:
        st.header("Configuration")
        
        # API Key input
        api_key = st.text_input(
            "Dune API Key",
            type="password",
            help="Get your API key from https://dune.com/settings/api"
        )
        
        if not api_key:
            api_key = os.getenv('DUNE_API_KEY')
        
        st.header("Time Frame")
        timeframe = st.selectbox(
            "Select time range:",
            ["1D", "7D", "14D", "1M", "1Y"],
            index=2  # Default to 14D
        )
        
        # Fetch data button
        fetch_button = st.button("🔄 Fetch Latest Data", use_container_width=True)
    
    # Main content area
    if not api_key:
        st.warning("Please enter your Dune API key in the sidebar to fetch data.")
        st.info("You can get a free API key from [Dune Analytics](https://dune.com/settings/api)")
        return
    
    # Initialize session state for data
    if 'gas_data' not in st.session_state:
        st.session_state.gas_data = None
        st.session_state.last_fetch = None
    
    # Fetch data
    if fetch_button or st.session_state.gas_data is None:
        try:
            with st.spinner("Fetching gas price data from Dune..."):
                df = fetch_dune_query(5806068, api_key)
                df['time'] = pd.to_datetime(df['time'])
                df = df.sort_values('time')
                st.session_state.gas_data = df
                st.session_state.last_fetch = datetime.now()
                st.success("Data fetched successfully!")
        except Exception as e:
            st.error(f"Error fetching data: {str(e)}")
            return
    
    # Display data if available
    if st.session_state.gas_data is not None:
        df = st.session_state.gas_data.copy()
        
        # Filter by timeframe
        filtered_df = filter_data_by_timeframe(df, timeframe)
        
        if len(filtered_df) == 0:
            st.warning(f"No data available for the selected timeframe ({timeframe})")
            return
        
        # Display metrics
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            current_median = filtered_df['median_gas_price'].iloc[-1]
            st.metric(
                "Current Median Gas Price",
                f"{current_median:.2f} Gwei"
            )
        
        with col2:
            avg_median = filtered_df['median_gas_price'].mean()
            st.metric(
                f"Avg Median ({timeframe})",
                f"{avg_median:.2f} Gwei"
            )
        
        with col3:
            max_median = filtered_df['median_gas_price'].max()
            st.metric(
                f"Peak ({timeframe})",
                f"{max_median:.2f} Gwei"
            )
        
        with col4:
            min_median = filtered_df['median_gas_price'].min()
            st.metric(
                f"Lowest ({timeframe})",
                f"{min_median:.2f} Gwei"
            )
        
        # Create and display chart
        fig = create_gas_price_chart(
            filtered_df, 
            f"Ethereum Gas Prices - {timeframe} View"
        )
        st.plotly_chart(fig, use_container_width=True)
        
        # Data export section
        st.subheader("📊 Data Export")
        col1, col2 = st.columns([2, 1])
        
        with col1:
            if st.session_state.last_fetch:
                st.write(f"Last updated: {st.session_state.last_fetch.strftime('%Y-%m-%d %H:%M:%S')}")
            st.write(f"Showing {len(filtered_df)} data points for {timeframe} timeframe")
        
        with col2:
            csv_data = filtered_df.to_csv(index=False)
            st.download_button(
                label="📁 Download CSV",
                data=csv_data,
                file_name=f"ethereum_gas_prices_{timeframe}_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv",
                use_container_width=True
            )
        
        # Show sample data
        with st.expander("🔍 View Sample Data"):
            st.dataframe(
                filtered_df.tail(10).round(2),
                use_container_width=True
            )

if __name__ == "__main__":
    main()