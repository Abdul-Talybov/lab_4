import streamlit as st
import pandas as pd
from db import get_conn
from io import BytesIO

conn = get_conn()

selected_table = 'trades'

query = f"SELECT * FROM {selected_table}"
df = pd.read_sql(query, conn)

st.subheader("Фильтры")

numeric_cols = df.select_dtypes(include=['int64', 'float64']).columns.tolist()
object_cols = df.select_dtypes(include=['object']).columns.tolist()


df["Дата"] = pd.to_datetime(df["Дата"], errors='coerce')
min_date = df["Дата"].min()
max_date = df["Дата"].max()
start_date, end_date = st.date_input("Период", [min_date, max_date])
df = df[(df["Дата"] >= pd.to_datetime(start_date)) & (df["Дата"] <= pd.to_datetime(end_date))]

# Загружаем список ресурсов из файла
with open("resources.txt", "r", encoding="utf-8") as f:
    resources_list = [line.strip() for line in f if line.strip()]

selected_resources = st.multiselect(
    "Фильтр по наименованию инструмента",
    options=resources_list,
    default=resources_list
)
df = df[df["НаименованиеИнструмента"].str.contains('|'.join(selected_resources), na=False)]


for col in object_cols:
    if col != "НаименованиеИнструмента" and col != "Дата":
        unique_values = df[col].dropna().unique().tolist()
        selected_values = st.multiselect(
            f"Фильтр по {col}",
            options=unique_values,
            default=unique_values
        )
        df = df[df[col].isin(selected_values)]

for col in numeric_cols:
    min_val = float(df[col].min())
    max_val = float(df[col].max())
    range_vals = st.slider(
        f"Диапазон {col}",
        min_value=min_val,
        max_value=max_val,
        value=(min_val, max_val)
    )
    df = df[(df[col] >= range_vals[0]) & (df[col] <= range_vals[1])]

st.subheader("Отфильтрованные данные")
st.dataframe(df, use_container_width=True)

st.subheader("Экспорт")
def convert_df_csv(df):
    return df.to_csv(index=False).encode('utf-8')

def convert_df_excel(df):
    output = BytesIO()
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        df.to_excel(writer, index=False, sheet_name='Sheet1')
    return output.getvalue()

col1, col2 = st.columns(2)
with col1:
    csv = convert_df_csv(df)
    st.download_button(
        label="Скачать CSV",
        data=csv,
        file_name=f"{selected_table}_filtered.csv",
        mime="text/csv"
    )
with col2:
    excel = convert_df_excel(df)
    st.download_button(
        label="Скачать Excel",
        data=excel,
        file_name=f"{selected_table}_filtered.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

conn.close()