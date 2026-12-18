import csv
from io import StringIO
from importlib.util import find_spec

import streamlit as st
import pandas as pd
from pricing import load_quotes, recommend
import dashboard

st.set_page_config(page_title='Service Pricing Lab', layout='wide')
market = dashboard.market_selector("Serviços")
if market != "Serviços":
    if not all(find_spec(pkg) for pkg in ("shapely", "altair", "pyarrow")):
        st.warning("Para abrir este mercado, instale requirements-dashboard.txt.")
        st.stop()
    dashboard.render(market)
    st.stop()

st.title('Service Pricing Lab')
st.caption('Portfolio demo | Synthetic market quotes — not live market research')
try:
    groups = load_quotes('data/demo_quotes.csv')
except (OSError, ValueError, csv.Error) as exc:
    st.error(f'Check data/demo_quotes.csv. {exc}')
    st.stop()
key = st.selectbox('Comparable service segment', list(groups), format_func=lambda k:' · '.join(k))
cost = st.number_input('Fully loaded job cost (BRL)', min_value=1.0, value=100.0)
margin = st.slider('Target margin (%)',0,60,20)/100
fees = st.slider('Revenue-based fees (%)',0,30,8)/100
try:
    result = recommend(groups[key], cost, margin, fees)
except ValueError as exc:
    st.error(f'Check the selected quotes and pricing inputs. {exc}')
    st.stop()
cols = st.columns(3)
for col, strategy in zip(cols,['aggressive','balanced','premium']):
    col.metric(strategy.title(), f"R$ {result[strategy]:,}")
st.write(f"Cost floor: R$ {result['floor']:,} | Comparable observations: {result['n']} | Evidence: {result['evidence']}")
if result['floor_binds']:
    st.warning('Cost floor exceeds the market median. Review costs or positioning.')
st.caption(f'Raw quotes before filtering ({len(groups[key])})')
st.bar_chart(pd.DataFrame({'price': [float(p) for p in sorted(groups[key])]}))

row = dict(service=key[0], region=key[1], scope=key[2], **result)
median = format(result['median'], 'f')
row['median'] = median.rstrip('0').rstrip('.') if '.' in median else median
output = StringIO(newline='')
writer = csv.DictWriter(output, fieldnames=row.keys())
writer.writeheader()
writer.writerow(row)
st.download_button('Export recommendation CSV', output.getvalue().encode('utf-8'),
                   'recommendation.csv', 'text/csv')
