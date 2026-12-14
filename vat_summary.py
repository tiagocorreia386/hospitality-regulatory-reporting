import argparse
import pandas as pd

VAT_COLUMNS = [
    "NIF",
    "Invoice",
    "VAT Rate / Exemption",
    "Taxable Amount (€)",
    "VAT Amount (€)"
]

def export_vat_data(vat_data, client_names, output_path):

    # Create DataFrame
    df_vat = pd.DataFrame(vat_data, columns=VAT_COLUMNS)

    if df_vat.empty:
        print("No VAT data available to export.")
        return

    # Add client name
    df_vat["NIF"] = df_vat["NIF"].astype(str).str.strip()

    df_vat.insert(
        1,
        "Name",
        df_vat["NIF"].map(client_names)
    )

    # Validate client names
    if df_vat["Name"].isna().any() or df_vat["Name"].eq("").any():
        missing_nifs = df_vat.loc[
            df_vat["Name"].isna() | df_vat["Name"].eq(""),
            "NIF"
        ].unique().tolist()

        raise ValueError(
            f"Missing client names for NIFs: {missing_nifs}"
        )

    # Extract VAT percentage
    vat_rates = (
        df_vat["VAT Rate / Exemption"]
        .str.extract(r"^\s*(\d+(?:[.,]\d+)?)\s*%")[0]
        .str.replace(",", ".", regex=False)
    )

    exempt = df_vat['VAT Rate / Exemption'].str.contains(r'^\s*(?:isento|isenção)\b', case=False, na=False)
    vat_rates = vat_rates.mask(vat_rates.isna() & exempt & df_vat['VAT Amount (€)'].eq(0), '0')

    if vat_rates.isna().any():
        raise ValueError(
            "Some VAT descriptions do not contain a valid percentage."
        )

    df_vat.insert(
        3,
        "VAT Rate (%)",
        vat_rates.astype(float)
    )

    # Create summary by NIF, name and VAT rate
    df_summary = (
        df_vat.groupby(
            ["NIF", "Name", "VAT Rate (%)"],
            as_index=False
        )[["Taxable Amount (€)", "VAT Amount (€)"]]
        .sum()
        .sort_values(["NIF", "VAT Rate (%)"])
        .reset_index(drop=True)
    )

    # Round monetary values
    for df in (df_vat, df_summary):
        for column in ["Taxable Amount (€)", "VAT Amount (€)"]:
            df[column] = df[column].round(2)

    # Export to Excel
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:

        df_vat.to_excel(
            writer,
            sheet_name="Data",
            index=False
        )

        df_summary.to_excel(
            writer,
            sheet_name="Summary",
            index=False
        )

        for sheet in writer.sheets.values():

            sheet.freeze_panes = "A2"
            sheet.auto_filter.ref = sheet.dimensions

            headers = {
                cell.value: cell.column
                for cell in sheet[1]
            }

            for column_name in [
                "Taxable Amount (€)",
                "VAT Amount (€)"
            ]:
                column = headers[column_name]

                for row in range(2, sheet.max_row + 1):
                    sheet.cell(
                        row=row,
                        column=column
                    ).number_format = '#,##0.00'

            # Automatically adjust column widths
            for column_cells in sheet.columns:
                letter = column_cells[0].column_letter

                max_length = max(
                    len(str(cell.value or ""))
                    for cell in column_cells
                )

                sheet.column_dimensions[letter].width = min(
                    max_length + 3, 65
                )

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Summarise local invoice VAT data")
    parser.add_argument("source")
    parser.add_argument("clients", help="Workbook with NIF and Name columns")
    parser.add_argument("output")
    args = parser.parse_args()
    data = pd.read_excel(args.source, dtype={"NIF": str})
    clients = pd.read_excel(args.clients, dtype={"NIF": str})
    export_vat_data(data.to_dict("records"), clients.set_index("NIF")["Name"].to_dict(), args.output)
