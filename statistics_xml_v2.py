import argparse
import calendar
from datetime import datetime
import xml.etree.ElementTree as ET
from xml.dom import minidom
import pandas as pd


def write_statistics(file_path, ANO, MES, DATA, out_path):
    # Read the required dataframes
    df_info = pd.read_excel(file_path, sheet_name="Info")
    df_data = pd.read_excel(file_path, sheet_name="Data")

    # Clean client names
    df_data["Clientes"] = df_data["Clientes"].astype("string").str.strip()
    df_info["Clientes"] = df_info["Clientes"].astype("string").str.strip()

    # Data sheet is the master list.
    # Only clients with a Referencia need to be reported to INE.
    active_clients = df_data.loc[
        df_data["Referencia"].notna()
        & df_data["Clientes"].notna(),
        ["Clientes", "Referencia", "Quartos", "Camas_Solteiro", "Camas_Casal", "BC105", "BC151", "BC158"]
    ].copy()

    # Remove accidental duplicate rows, if any
    active_clients = active_clients.drop_duplicates(subset=["Clientes"])

    if active_clients[['BC105', 'BC151', 'BC158']].isna().any().any():
        raise ValueError('Missing per-property survey answers.')
    for column in ['BC105', 'BC151', 'BC158']:
        values = pd.to_numeric(active_clients[column], errors='raise')
        if values.isna().any() or (values % 1 != 0).any():
            raise ValueError('Survey response codes must be whole numbers.')
        active_clients[column] = values.astype(int)
    unique_clients = active_clients["Clientes"].tolist()

    # Only clients on the reporting master list are in scope.
    df_info = df_info[df_info['Clientes'].isin(unique_clients)].copy()
    if df_info[['Country Code', 'pessoas', 'noites', 'volume']].isna().any().any() or df_info['Country Code'].astype(str).str.strip().eq('').any():
        raise ValueError('Missing country code, guest count, nights or revenue for a reportable client.')
    for column in ['pessoas', 'noites']:
        if (df_info[column] < 0).any() or (df_info[column] % 1 != 0).any():
            raise ValueError('Guest counts and nights must be non-negative whole numbers.')

    # calculate the n dormidas
    df_info["pessoas_x_noites"] = df_info["pessoas"] * df_info["noites"]

    # Pre-aggregate guest info by client + country
    agg = (
        df_info
        .groupby(["Clientes", "Country Code"], as_index=False)
        .agg(
            pessoas=("pessoas", "sum"),
            noites=("noites", "sum"),
            volume=('volume', "sum"),
            pessoas_x_noites=("pessoas_x_noites", "sum"),
        )
    )

    # Namespaces
    NS_FORMS = "http://ine.pt/public/xsd/forms"
    NS_XSI = "http://www.w3.org/2001/XMLSchema-instance"

    ET.register_namespace("", NS_FORMS)
    ET.register_namespace("xsi", NS_XSI)

    def tag(name):
        return f"{{{NS_FORMS}}}{name}"

    # Root element
    ine = ET.Element(tag("ine"),
        {
            f"{{{NS_XSI}}}schemaLocation":
            "http://ine.pt/public/xsd/forms_upload_v1.xsd"
        }
    )

    # Header
    header = ET.SubElement(ine, tag("header"), chave="EXAMPLE-KEY")
    geracao = ET.SubElement(header, tag("geracao"))
    ET.SubElement(geracao, tag("data")).text = datetime.now().isoformat(timespec="seconds")

    software = ET.SubElement(geracao, tag("software"), ver="1.0")
    software.text = "SOFTWARE HOUSE"

    ET.SubElement(header, tag("qual")).text = "REAL"

    # Respostas
    respostas = ET.SubElement(ine, tag("respostas"))
    days_in_month = calendar.monthrange(ANO, MES)[1]

    # ---- Main loop: one <resposta> per client ----
    for _, client_data in active_clients.iterrows():

        client = client_data["Clientes"]

        estab_code  = str(int(client_data["Referencia"]))
        room_number = str(int(client_data["Quartos"]))
        single_beds = str(int(client_data["Camas_Solteiro"]))
        double_beds = str(int(client_data["Camas_Casal"]))

        client_agg = agg.loc[agg["Clientes"] == client].copy()

        # get the required totals
        total_noites = int(min(days_in_month, client_agg["noites"].sum()))
        total_revenue = int(client_agg["volume"].sum())

        # totals for PT
        pt = client_agg.loc[client_agg["Country Code"] == "PT"]
        pt_pessoas = int(pt["pessoas"].sum()) if not pt.empty else 0
        pt_noites = int(pt["noites"].sum()) if not pt.empty else 0
        pt_pessoas_x_noites = int(pt["pessoas_x_noites"].sum()) if not pt.empty else 0

        # ---- Build XML nodes for this client ----
        resposta = ET.SubElement(respostas, tag("resposta"))
    
        # header
        referencia = ET.SubElement(resposta, tag("referencia"))
        ET.SubElement(referencia, tag("inq")).text = "IPHH"
        ET.SubElement(referencia, tag("estab")).text = str(estab_code)

        mensal = ET.SubElement(referencia, tag("mensal"))
        ET.SubElement(mensal, tag("ano")).text = str(ANO)
        ET.SubElement(mensal, tag("sub-periodo")).text = f"{MES:02d}"

        dados = ET.SubElement(resposta, tag("dados"), tipo="normal", ult_actualizacao=DATA)

        # answers
        valores = {
            "BC105": str(int(client_data["BC105"])),                                      # empreasa em atividade
            "BC107": str(days_in_month),                        # total days in the month in activity
            "BC151": str(int(client_data["BC151"])),                                       # nao tem funcionamento sazonal
            "BC158": str(int(client_data["BC158"])),                                       # tem quarto disponivel a pessoas com mobilidade reduzida
            "VPP_1": str(pt_pessoas),	                        # Portugueses residentes em Portugal que entraram no mês
            "VPP_2": str(pt_pessoas),	                        # Portugueses residentes em Portugal que dormiram no mês
            "VPP_3": str(pt_pessoas_x_noites),	                # Portugueses residentes em Portugal Nº de Dormidas
            f"V110{room_number}": "1",                          # tipologia do apartamento
            "V118": str(single_beds),                           # total de camas individuais
            "V119": str(double_beds),                           # total de camas de casal
            f"V120{room_number}": str(total_noites),            # total de noites
            f"V150": str(total_revenue),                        # total volume de negocios sem IVA e sem VAT  
            f"V151": str(total_revenue),                        # total volume de negocios sem IVA e sem VAT (mesmo de cima ja que nao temos restauração)
            F"V152": "0",                                       # total volume de negocios da restauração
        }

        # If there were no overnight stays during the month
        if total_noites == 0:
            valores["BC150"] = "1"

        # now create the remaining data for foreign people
        for _, r in client_agg.iterrows():
            cc = str(r["Country Code"]).strip()
            if (cc != "PT"):
                pessoas = r["pessoas"]
                noites = r["noites"]
                pessoas_x_noites = r["pessoas_x_noites"]

                valores[f"pais__{cc}____V1"] = str(int(pessoas))
                valores[f"pais__{cc}____V2"] = str(int(pessoas))
                valores[f"pais__{cc}____V3"] = str(int(pessoas_x_noites))

        # remove zero-value PT / VEP fields
        for k in [
            "VPP_1", "VPP_2", "VPP_3"
        ]:
            if k in valores and int(valores[k]) == 0:
                del valores[k]

        # write the answers
        for nome, valor in valores.items():
            v = ET.SubElement(dados, tag("v"), nome=nome)
            v.text = valor

    # Pretty print
    rough_xml = ET.tostring(ine, encoding="utf-8")
    parsed = minidom.parseString(rough_xml)
    pretty_xml = parsed.toprettyxml(indent="  ")

    pretty_xml = "\n".join(
        line for line in pretty_xml.splitlines()
        if not line.strip().startswith("<?xml")
    )
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(pretty_xml)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Historical statistical reporting example")
    parser.add_argument("source")
    parser.add_argument("year", type=int)
    parser.add_argument("month", type=int, choices=range(1,13))
    parser.add_argument("updated", help="ISO timestamp")
    parser.add_argument("output")
    args = parser.parse_args()
    write_statistics(args.source, args.year, args.month, datetime.fromisoformat(args.updated).isoformat(timespec="seconds"), args.output)
