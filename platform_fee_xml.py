import argparse
from pathlib import Path
import pandas as pd
import xml.etree.ElementTree as ET

NS = "http://www.dgci.gov.pt/2002/OT"
ET.register_namespace("", NS)

def _fmt_amount(x) -> str:
    # always write 2 decimals
    try:
        return f"{float(x):.2f}"
    except Exception:
        return "0.00"

def _indent(elem, level=0):
    # Pretty-print XML (ElementTree-compatible)
    i = "\n" + level * "  "
    if len(elem):
        if not elem.text or not elem.text.strip():
            elem.text = i + "  "
        for child in elem:
            _indent(child, level + 1)
        if not elem.tail or not elem.tail.strip():
            elem.tail = i
    else:
        if level and (not elem.tail or not elem.tail.strip()):
            elem.tail = i


def write_examples(df_host_totals, ANO, MES, out_dir):
    # Deliberately non-operational identifiers. Historical format, for review only.
    tax_office = "EXAMPLE"
    AIRBNB = {"Beneficiario": "EXAMPLE-A", "NIFEstrangeiro": "EXAMPLE-A", "Pais": "372", "TipoRend": "08", "Tributacao": "02"}
    BOOKING = {"Beneficiario": "EXAMPLE-B", "NIFEstrangeiro": "EXAMPLE-B", "Pais": "528", "TipoRend": "08", "Tributacao": "02"}
    if df_host_totals['NIF'].isna().any() or df_host_totals['NIF'].astype(str).str.strip().eq('').any():
        raise ValueError('Missing tax-number mapping; no XML generated.')
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=False)
    # Group by host_name and totals
    df_grouped = (
        df_host_totals
        .groupby("NIF", as_index=False)
        .agg({
            "Client": "first",   # keeps one client name per NIF
            "AirBnb": "sum",
            "Booking": "sum"
        })
    )
    for _, r in df_grouped.iterrows():
        nif = str(int(r["NIF"]))
        airbnb_val = _fmt_amount(r.get("AirBnb", 0))
        booking_val = _fmt_amount(r.get("Booking", 0))

        root = ET.Element(f"{{{NS}}}Modelo30")

        ET.SubElement(root, f"{{{NS}}}Declarante").text = nif
        ET.SubElement(root, f"{{{NS}}}Ano").text = str(ANO)
        ET.SubElement(root, f"{{{NS}}}SF").text = tax_office
        ET.SubElement(root, f"{{{NS}}}Tipo").text = "1"
        ET.SubElement(root, f"{{{NS}}}Mes").text = str(MES)

        ET.SubElement(root, f"{{{NS}}}Retidas")  # empty tag

        # Registo 1 (Airbnb)
        reg1 = ET.SubElement(root, f"{{{NS}}}Registo", {"numero": "1"})
        for k in ["Beneficiario", "NIFEstrangeiro", "Pais", "TipoRend"]:
            ET.SubElement(reg1, f"{{{NS}}}{k}").text = AIRBNB[k]
        ET.SubElement(reg1, f"{{{NS}}}Rendimento").text = airbnb_val
        ET.SubElement(reg1, f"{{{NS}}}Tributacao").text = AIRBNB["Tributacao"]

        # Registo 2 (Booking)
        if booking_val != "0.00":
            reg2 = ET.SubElement(root, f"{{{NS}}}Registo", {"numero": "2"})
            for k in ["Beneficiario", "NIFEstrangeiro", "Pais", "TipoRend"]:
                ET.SubElement(reg2, f"{{{NS}}}{k}").text = BOOKING[k]
            ET.SubElement(reg2, f"{{{NS}}}Rendimento").text = booking_val
            ET.SubElement(reg2, f"{{{NS}}}Tributacao").text = BOOKING["Tributacao"]

        # Make XML human-readable
        _indent(root)

        xml_path = out_dir / f"modelo30_{nif}_{ANO}_{MES}.xml"
        ET.ElementTree(root).write(xml_path, encoding="ISO-8859-1", xml_declaration=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate example XML only; not for submission")
    parser.add_argument("source")
    parser.add_argument("year", type=int)
    parser.add_argument("month", type=int, choices=range(1,13))
    parser.add_argument("output_directory")
    args = parser.parse_args()
    write_examples(pd.read_excel(args.source), args.year, args.month, args.output_directory)
