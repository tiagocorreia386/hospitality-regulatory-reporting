# Offline version: generate a local XML file, never submit it.
import argparse
from decimal import Decimal
import os
import pandas as pd
import xml.etree.ElementTree as ET

parser = argparse.ArgumentParser()
parser.add_argument('source')
parser.add_argument('--year', type=int, choices=range(2000,2101), required=True)
parser.add_argument('--month', type=int, choices=range(1,13), required=True)
parser.add_argument('--nightly-rate', type=Decimal, required=True, help='Applicable euro amount per taxable night')
args = parser.parse_args()
if not args.nightly_rate.is_finite() or args.nightly_rate <= 0:
    parser.error('Nightly rate must be a positive finite amount.')
SCRIPT_DIR = os.getcwd()
df_TMT = pd.read_excel(args.source)
ANO, MES = args.year, args.month
# ---- CONFIG ----

# Validate RNAL column: no NaNs or empty values allowed
if df_TMT["RNAL"].isna().any():
    raise ValueError("RNAL column contains NaN values. Fix the Excel file before continuing.")
if (df_TMT["RNAL"].astype(str).str.strip() == "").any():
    raise ValueError("RNAL column contains empty strings. Fix the Excel file before continuing.")

# Ensure Valor TMT mensal is numeric
df_TMT["Valor TMT mensal"] = pd.to_numeric(df_TMT["Valor TMT mensal"], errors="raise")

def taxable_nights(amount):
    amount = Decimal(str(amount))
    if not amount.is_finite() or amount < 0:
        raise ValueError('Monthly tax amount must be non-negative and finite.')
    nights = amount / args.nightly_rate
    if nights != nights.to_integral_value():
        raise ValueError('Monthly tax amount does not correspond to a whole number of nights at the supplied rate.')
    return int(nights)

df_TMT['Taxable nights'] = df_TMT['Valor TMT mensal'].map(taxable_nights)

# ---- BUILD XML ----
root = ET.Element("declaracoes")

ET.SubElement(root, "ano").text = str(ANO)
ET.SubElement(root, "mes").text = str(MES)

# Total taxable nights, reconciled to the individual declarations.
root_total = int(df_TMT["Taxable nights"].sum())
ET.SubElement(root, "dorm_totais_pagas").text = str(root_total)

for _, row in df_TMT.iterrows():
    valor = int(row["Taxable nights"])

    declaracao = ET.SubElement(root, "declaracao")

    # order EXACTLY like your example
    ET.SubElement(declaracao, "cod_rnal_ou_rnet").text = str(row["RNAL"]).strip()
    ET.SubElement(declaracao, "dorm_pagas").text = str(valor)

    for i in range(1, 11):
        ET.SubElement(declaracao, f"dorm_excluidas_{i}").text = "0"

# ---- WRITE FILE ----
output_path = os.path.join(SCRIPT_DIR, f"declaracoes_{ANO}_{MES:02d}.xml")
tree = ET.ElementTree(root)

ET.indent(tree, space="    ", level=0)
tree.write(output_path, encoding="utf-8", xml_declaration=True)

print(f"XML generated: {output_path}")
