"""Prepare monthly fee and VAT reports using invented reservation data."""
import argparse
import tempfile
from pathlib import Path

import pandas as pd

from host_fee_totals import monthly_totals
from platform_fee_xml import write_examples
from vat_summary import export_vat_data


def run(folder):
    reservations = pd.DataFrame({
        'Reservado': pd.to_datetime(['2025-01-01', '2025-01-03', '2025-01-04', '2025-02-01']),
        'host_name': ['Host A', 'Host A', 'Host B', 'Host A'],
        'taxa_servico_anfitriao': [5, 7, 9, 100],
    })
    clients = pd.DataFrame({
        'Name Airbnb': ['Host A', 'Host B'], 'NIF': ['000000000', '000000001'],
        'MODELO 30 discard': ['N', 'Y'],
    })
    fees = monthly_totals(reservations, clients, 2025, 1)
    fees['Booking'] = 3
    write_examples(fees, 2025, 1, folder / 'xml')
    print('January platform fees (fictional):')
    print(fees[['Client', 'AirBnb', 'Booking']].to_string(index=False))
    invoices = [
        ['000000000', 'TEST-1', '5%', 100, 5],
        ['000000000', 'TEST-2', '5% reduced', 20, 1],
        ['000000000', 'TEST-3', '20,0%', 50, 10],
        ['000000000', 'TEST-4', 'Isento Artigo 9.º do CIVA', 30, 0],
    ]
    output = folder / 'vat.xlsx'
    export_vat_data(invoices, {'000000000': 'Example'}, output)
    summary = pd.read_excel(output, sheet_name='Summary')
    print('\nVAT summary (fictional):')
    print(summary[['VAT Rate (%)', 'Taxable Amount (€)', 'VAT Amount (€)']].to_string(index=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='Create a new folder for the fictional reports.')
    args = parser.parse_args()
    if args.output:
        args.output.mkdir(parents=True, exist_ok=False)
        run(args.output.resolve())
    else:
        with tempfile.TemporaryDirectory() as temp:
            run(Path(temp))
