import argparse
import pandas as pd


def monthly_totals(base_df, client_details, ANO, MES):
    # filter for year and month
    df_filtered = base_df[
        (base_df["Reservado"].dt.year == ANO) &
        (base_df["Reservado"].dt.month == MES)
    ]

    if df_filtered['host_name'].isna().any() or df_filtered['host_name'].astype(str).str.strip().eq('').any():
        raise ValueError('Missing host name in monthly fee records.')

    # Group by host_name and totals
    df_host_totals = (df_filtered.groupby("host_name", as_index=False)["taxa_servico_anfitriao"].sum())

    # treat this df
    df_host_totals = df_host_totals.rename(columns={"host_name": "Client", "taxa_servico_anfitriao": "AirBnb"})
    df_host_totals[["Booking", "NIF"]] =  pd.NA


    # Remove clients flagged to discard (MODELO 30 discard == "Y")
    discard_list = (client_details.loc[client_details["MODELO 30 discard"] == "Y", "Name Airbnb"].dropna().unique())
    df_host_totals = df_host_totals[~df_host_totals["Client"].isin(discard_list)].copy()

    map_airbnb_to_nif = (client_details.dropna(subset=["Name Airbnb", "NIF"]).set_index("Name Airbnb")["NIF"])
    df_host_totals["NIF"] = df_host_totals["Client"].map(map_airbnb_to_nif)
    missing = df_host_totals['NIF'].isna() | df_host_totals['NIF'].astype(str).str.strip().eq('')
    if missing.any():
        raise ValueError('Missing tax-number mapping for one or more non-excluded hosts.')
    return df_host_totals


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Aggregate monthly platform fees from a local workbook")
    parser.add_argument("source")
    parser.add_argument("clients")
    parser.add_argument("year", type=int)
    parser.add_argument("month", type=int, choices=range(1,13))
    parser.add_argument("output")
    args = parser.parse_args()
    base_df = pd.read_excel(args.source, parse_dates=["Reservado"])
    clients = pd.read_excel(args.clients, dtype={"NIF": "string"})
    monthly_totals(base_df, clients, args.year, args.month).to_excel(args.output, index=False)
