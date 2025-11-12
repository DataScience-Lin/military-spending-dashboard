import streamlit as st
import pandas as pd
import plotly.express as px  # Import Plotly Express

# --- Page Configuration ---
st.set_page_config(
    page_title="Military Spending Dashboard",
    page_icon="🛡️",
    layout="wide",
)

# --- Data Loading and Transformation ---
@st.cache_data
def load_and_prepare_data():
    try:
        df_raw = pd.read_excel('sipri_data.xlsx', sheet_name='Constant (2023) US$', skiprows=5)
    except ValueError:
        st.warning("Could not find sheet by name. Attempting to load second sheet by position...")
        df_raw = pd.read_excel('sipri_data.xlsx', sheet_name=1, skiprows=5)
    except FileNotFoundError:
        st.error("FATAL ERROR: 'sipri_data.xlsx' not found. Please place the file in the same folder as this app.")
        st.stop()

    df_raw = df_raw.rename(columns={'Country': 'Name'})
    id_vars = ['Name', 'Notes']
    value_vars = [col for col in df_raw.columns if isinstance(col, (int, float)) and col > 1948]
    
    df_long = pd.melt(df_raw, id_vars=id_vars, value_vars=value_vars, var_name='Year', value_name='Spending')
    df_long['Spending'] = pd.to_numeric(df_long['Spending'], errors='coerce')
    df_long = df_long.dropna(subset=['Spending'])

    exclude_list = ['Africa', 'N. America', 'S. America', 'Asia & Oceania', 'Europe', 'Middle East', 
                    'NATO (Total)', 'EU (Total)', 'World (Total)']
    df_countries_long = df_long[~df_long['Name'].isin(exclude_list)].copy()
    
    df_wide = df_countries_long.pivot_table(index='Name', columns='Year', values='Spending').reset_index()
    df_wide.columns = [str(col) if str(col).isnumeric() else col for col in df_wide.columns]

    return df_wide, df_countries_long

@st.cache_data
def calculate_rank_analysis(df, start_year, end_year):
    df_start = df[df['Year'] == start_year].copy()
    df_end = df[df['Year'] == end_year].copy()

    df_start['Rank'] = df_start['Spending'].rank(ascending=False, method='min')
    df_end['Rank'] = df_end['Spending'].rank(ascending=False, method='min')

    df_merged = pd.merge(df_start[['Name', 'Rank']], df_end[['Name', 'Rank']], on='Name', suffixes=(f'_{start_year}', f'_{end_year}'))
    df_merged['Rank_Change'] = df_merged[f'Rank_{start_year}'] - df_merged[f'Rank_{end_year}']
    
    most_improved = df_merged.sort_values(by='Rank_Change', ascending=False)
    biggest_fall = df_merged.sort_values(by='Rank_Change', ascending=True)

    return most_improved.head(10), biggest_fall.head(10)

# --- Main Streamlit App Layout ---
st.title("🛡️ Global Military Spending Analysis")
st.markdown("Data from the Stockholm International Peace Research Institute (SIPRI). All figures are in millions of constant 2023 US dollars.")

df_wide, df_long = load_and_prepare_data()

tab1, tab2, tab3 = st.tabs(["📊 Yearly Snapshot", "📈 Historical Trends", "🚀 Rank Analysis"])

# --- TAB 1: YEARLY SNAPSHOT ---
with tab1:
    st.header("Top Spending Countries by Year")
    
    year_list = sorted([int(col) for col in df_wide.columns if col.isnumeric()])

    col1, col2 = st.columns([0.7, 0.3])
    with col1:
        selected_year = st.slider("Select a Year:", min_value=min(year_list), max_value=max(year_list), value=max(year_list))
    with col2:
        top_n = st.number_input("Number of countries to show:", min_value=5, max_value=50, value=15)
    
    selected_year_str = str(selected_year)
    
    # --- FINAL, GUARANTEED SORTING LOGIC WITH PLOTLY ---
    # 1. Prepare and sort the data as before
    chart_data = df_wide[['Name', selected_year_str]].copy()
    chart_data = chart_data.dropna(subset=[selected_year_str])
    top_data = chart_data.sort_values(by=selected_year_str, ascending=False).head(top_n)
    
    # 2. Create a Plotly Express figure
    # This chart is more powerful and respects the data order.
    fig = px.bar(
        top_data, 
        x='Name', 
        y=selected_year_str,
        title=f"Top {top_n} Countries by Military Spending in {selected_year}",
        labels={'Name': 'Country', selected_year_str: 'Spending (Millions USD)'}
    )
    
    # 3. This crucial line tells Plotly to maintain the sorted order from our DataFrame
    # instead of re-sorting alphabetically.
    fig.update_xaxes(categoryorder='total descending')

    # 4. Display the Plotly chart in Streamlit
    st.plotly_chart(fig, use_container_width=True)
    
    with st.expander(f"View data for Top {top_n} in {selected_year}"):
        st.dataframe(top_data.set_index('Name'))

# --- THE REST OF THE TABS REMAIN THE SAME ---
# --- TAB 2: HISTORICAL TRENDS ---
with tab2:
    # (Code for Tab 2 is unchanged)
    st.header("Compare Spending of Major Powers Over Time")
    all_countries = sorted(df_long['Name'].unique())
    default_countries = ['United States of America', 'China', 'Russia', 'United Kingdom', 'France', 'Germany', 'Japan', 'India', 'Saudi Arabia']
    valid_defaults = [country for country in default_countries if country in all_countries]
    selected_countries = st.multiselect("Select countries to compare:", options=all_countries, default=valid_defaults)
    if selected_countries:
        trend_df = df_long[df_long['Name'].isin(selected_countries)]
        trend_pivot = trend_df.pivot_table(index='Year', columns='Name', values='Spending')
        st.line_chart(trend_pivot, height=500)
        with st.expander("View Trend Data"):
            st.dataframe(trend_pivot)
    else:
        st.warning("Please select at least one country to display the trend.")

# --- TAB 3: RANK ANALYSIS ---
with tab3:
    # (Code for Tab 3 is unchanged)
    st.header("Analysis of Rank Changes Over Time")
    st.markdown("Discover which countries made the biggest leaps up or down the global spending rankings over a selected period.")
    rank_year_list = sorted(df_long['Year'].unique())
    col1, col2 = st.columns(2)
    with col1:
        start_index = rank_year_list.index(1980) if 1980 in rank_year_list else 0
        start_year_rank = st.selectbox("Select Start Year:", options=rank_year_list, index=start_index)
    with col2:
        end_year_rank = st.selectbox("Select End Year:", options=rank_year_list, index=len(rank_year_list)-1)
    if start_year_rank >= end_year_rank:
        st.error("End Year must be after Start Year.")
    else:
        most_improved, biggest_fall = calculate_rank_analysis(df_long, start_year_rank, end_year_rank)
        st.subheader(f"🚀 Most Improved (Rank Change {start_year_rank}-{end_year_rank})")
        st.dataframe(most_improved)
        st.subheader(f"📉 Biggest Fall (Rank Change {start_year_rank}-{end_year_rank})")
        st.dataframe(biggest_fall)