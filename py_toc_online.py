import os
import pandas as pd
from datetime import datetime


# get the script directory
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

RESERVATIONS_PATH = os.path.join(SCRIPT_DIR, "reservations_final.xlsx")
OUTPUT_PATH = os.path.join(SCRIPT_DIR, "reservations_occ.xlsx")


# -------------------------------------------------------------------------
# CONSTANTS
# -------------------------------------------------------------------------

AIRBNB_NIF = "EXAMPLE-SUPPLIER"
AIRBNB_NAME = "Example Platform Supplier"

JOURNAL = "CMP - Compras"
DOCUMENT_TYPE = "FC - Fatura de compra"
CURRENCY = "EUR"
THIRD_PARTY_CONTROL = "Fornecedor"

EXPENSE_ACCOUNT = 0  # Fictional example account; not a valid accounting import
SUPPLIER_ACCOUNT = 0  # Fictional example account; not a valid accounting import

VAT_CODE = (
    "310030 - Compras Intracomunitárias localizadas Madeira "
    "Op. gerais OBS Incorpóreos NOR"
)


# -------------------------------------------------------------------------
# FUNCTIONS
# -------------------------------------------------------------------------

def convert_date(value):
    """
    Convert the reservation date into a proper Python datetime.

    Handles:
    - pandas Timestamp
    - Python datetime
    - Excel serial date
    - date stored as text
    """

    if pd.isna(value):
        raise ValueError("Reservation date is empty")

    # Already a pandas/Python date
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()

    if isinstance(value, datetime):
        return value

    # Excel serial date, e.g. 46242
    if isinstance(value, (int, float)):
        return (
            pd.Timestamp("1899-12-30")
            + pd.to_timedelta(float(value), unit="D")
        ).to_pydatetime()

    # Date stored as text
    return pd.to_datetime(value, dayfirst=True).to_pydatetime()


# -------------------------------------------------------------------------
# READ RESERVATIONS
# -------------------------------------------------------------------------

reservations_df = pd.read_excel(RESERVATIONS_PATH)


required_columns = ["Reservas", "Date", "Value"]

missing_columns = [
    column
    for column in required_columns
    if column not in reservations_df.columns
]

if missing_columns:
    raise ValueError(
        f"Missing columns in reservations file: {missing_columns}"
    )


# Remove completely empty reservation rows
reservations_df = reservations_df.dropna(
    subset=["Reservas"]
).reset_index(drop=True)


# -------------------------------------------------------------------------
# CREATE SHEET 1
# -------------------------------------------------------------------------

sheet1_df = reservations_df[
    ["Reservas", "Date", "Value"]
].copy()

sheet1_df["Comisão Airbnb"] = sheet1_df["Reservas"].map(
    lambda reservation: f"Comisão Airbnb {reservation}"
)


# -------------------------------------------------------------------------
# CREATE SHEET 2
# -------------------------------------------------------------------------

occ_rows = []


for order_number, (_, row) in enumerate(reservations_df.iterrows(), start=1):

    reservation = str(row["Reservas"]).strip()

    date = convert_date(row["Date"])

    value = round(float(row["Value"]), 2)

    description = f"Comisão Airbnb {reservation}"

    # ------------------------------------------------------------------
    # ROW 1
    # Expense / Debit
    # ------------------------------------------------------------------

    debit_row = {
        "Número de ordem do lançamento *": order_number,
        "Diário *": JOURNAL,
        "Tipo de documento *": DOCUMENT_TYPE,
        "Data do lançamento *": date,
        "Data do documento *": date,
        "Moeda": CURRENCY,
        "Descrição *": description,
        "Vossa referência": reservation,
        "Controlo de terceiros *": THIRD_PARTY_CONTROL,
        "NIF do terceiro": AIRBNB_NIF,
        "Nome do terceiro": AIRBNB_NAME,
        "Código de conta a movimentar *": EXPENSE_ACCOUNT,
        "Descrição": description,
        "Débito": value,
        "Crédito": None,
        "Código de IVA": VAT_CODE,
    }

    occ_rows.append(debit_row)


    # ------------------------------------------------------------------
    # ROW 2
    # Supplier / Credit
    # ------------------------------------------------------------------

    credit_row = {
        "Número de ordem do lançamento *": order_number,
        "Diário *": JOURNAL,
        "Tipo de documento *": DOCUMENT_TYPE,
        "Data do lançamento *": date,
        "Data do documento *": date,
        "Moeda": CURRENCY,
        "Descrição *": description,
        "Vossa referência": reservation,
        "Controlo de terceiros *": THIRD_PARTY_CONTROL,
        "NIF do terceiro": AIRBNB_NIF,
        "Nome do terceiro": AIRBNB_NAME,
        "Código de conta a movimentar *": SUPPLIER_ACCOUNT,
        "Descrição": description,
        "Débito": None,
        "Crédito": value,
        "Código de IVA": None,
    }

    occ_rows.append(credit_row)


sheet2_df = pd.DataFrame(occ_rows)


# -------------------------------------------------------------------------
# SAVE EXCEL FILE
# -------------------------------------------------------------------------

with pd.ExcelWriter(
    OUTPUT_PATH,
    date_format="dd/mm/yyyy",
    datetime_format="dd/mm/yyyy"
) as writer:

    sheet1_df.to_excel(
        writer,
        sheet_name="Sheet1",
        index=False
    )

    sheet2_df.to_excel(
        writer,
        sheet_name="Sheet2",
        index=False
    )


print(
    f"✅ OCC file created successfully: {OUTPUT_PATH}"
)

print(
    f"✅ {len(reservations_df)} reservations processed"
)

print(
    f"✅ {len(sheet2_df)} accounting rows created"
)