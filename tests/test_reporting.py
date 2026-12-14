"""Checks for completeness, totals and formatting in historical report exports."""
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd

from host_fee_totals import monthly_totals
from platform_fee_xml import NS, write_examples
from statistics_xml_v2 import write_statistics
from vat_summary import export_vat_data

ROOT = Path(__file__).resolve().parents[1]


class ReportingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)

    def fee_inputs(self):
        base = pd.DataFrame({
            'Reservado': pd.to_datetime(['2025-01-01', '2025-01-03', '2025-01-04', '2025-02-01']),
            'host_name': ['Host A', 'Host A', 'Host B', 'Host A'],
            'taxa_servico_anfitriao': [5, 7, 9, 100],
        })
        clients = pd.DataFrame({
            'Name Airbnb': ['Host A', 'Host B'], 'NIF': ['000000000', '000000001'],
            'MODELO 30 discard': ['N', 'Y'],
        })
        return base, clients

    def test_fee_aggregation_and_exclusion(self):
        base, clients = self.fee_inputs()
        result = monthly_totals(base, clients, 2025, 1)
        self.assertEqual(result['AirBnb'].tolist(), [12])
        result['Booking'] = 3
        folder = self.folder / 'xml'
        write_examples(result, 2025, 1, folder)
        xml = ET.parse(next(folder.glob('*.xml')))
        self.assertEqual([x.text for x in xml.findall('.//x:Rendimento', {'x': NS})], ['12.00', '3.00'])

    def test_unmapped_host_rejected_before_xml(self):
        base, clients = self.fee_inputs()
        clients.loc[0, 'NIF'] = pd.NA
        with self.assertRaises(ValueError):
            monthly_totals(base, clients, 2025, 1)
        result = pd.DataFrame({'Client': ['Host A'], 'AirBnb': [12], 'Booking': [3], 'NIF': [None]})
        folder = self.folder / 'xml'
        with self.assertRaises(ValueError):
            write_examples(result, 2025, 1, folder)
        self.assertFalse(folder.exists())

    def stats_input(self, missing_country=False):
        path = self.folder / 'stats.xlsx'
        info = pd.DataFrame({
            'Clientes': ['A', 'A', 'A', 'C'],
            'Country Code': ['PT', 'GB', None if missing_country else 'GB', 'PT'],
            'pessoas': [2, 1, 2, 1], 'noites': [3, 2, 1, 10], 'volume': [50, 20, 30, 999],
        })
        data = pd.DataFrame({
            'Clientes': ['A', 'B', 'C'], 'Referencia': [1, 2, None],
            'Quartos': [1, 2, 1], 'Camas_Solteiro': [1, 1, 1], 'Camas_Casal': [1, 1, 1],
            'BC105': [20, 20, 20], 'BC151': [2, 2, 2], 'BC158': [1, 2, 1],
        })
        with pd.ExcelWriter(path) as writer:
            info.to_excel(writer, sheet_name='Info', index=False)
            data.to_excel(writer, sheet_name='Data', index=False)
        return path

    def test_statistics_country_totals_and_zero_stays(self):
        path = self.stats_input()
        output = self.folder / 'stats.xml'
        write_statistics(path, 2025, 1, '2025-02-01T10:00:00', output)
        ns = {'x': 'http://ine.pt/public/xsd/forms'}
        responses = ET.parse(output).findall('.//x:resposta', ns)
        self.assertEqual(len(responses), 2)
        answers = [{x.attrib['nome']: x.text for x in row.findall('.//x:v', ns)} for row in responses]
        self.assertEqual(answers[0]['VPP_3'], '6')
        self.assertEqual(answers[0]['pais__GB____V3'], '4')
        self.assertEqual(answers[0]['V150'], '100')
        self.assertEqual(answers[1]['BC150'], '1')
        self.assertEqual([a['BC158'] for a in answers], ['1', '2'])

    def test_missing_country_prevents_incomplete_statistics(self):
        path = self.stats_input(missing_country=True)
        output = self.folder / 'stats.xml'
        with self.assertRaises(ValueError):
            write_statistics(path, 2025, 1, '2025-02-01T10:00:00', output)
        self.assertFalse(output.exists())

    def run_tourist_tax(self, amounts):
        pd.DataFrame({'RNAL': ['DEMO-001', 'DEMO-002'], 'Valor TMT mensal': amounts}).to_excel(
            self.folder / 'TMT.xlsx', index=False)
        subprocess.run([sys.executable, str(ROOT / 'tourist_tax_xml.py'), 'TMT.xlsx',
                        '--year', '2025', '--month', '1', '--nightly-rate', '2'],
                       cwd=self.folder, check=True, timeout=60)
        return ET.parse(self.folder / 'declaracoes_2025_01.xml').getroot()

    def test_tourist_tax_euros_to_nights_and_total(self):
        root = self.run_tourist_tax([8, 14])
        self.assertEqual(root.findtext('ano'), '2025')
        self.assertEqual(root.findtext('mes'), '1')
        self.assertEqual(root.findtext('dorm_totais_pagas'), '11')
        self.assertEqual([x.findtext('dorm_pagas') for x in root.findall('declaracao')], ['4', '7'])
        self.assertTrue(all(len(x) == 12 for x in root.findall('declaracao')))

    def test_nonintegral_nights_rejected(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_tourist_tax([4.5, 4.5])
        self.assertFalse((self.folder / 'declaracoes_2025_01.xml').exists())

    def test_vat_exemption_and_rate_aggregation(self):
        values = [
            ['000000000', 'TEST-1', '5%', 100, 5],
            ['000000000', 'TEST-2', '5% reduced', 20, 1],
            ['000000000', 'TEST-3', '20,0%', 50, 10],
            ['000000000', 'TEST-4', 'Isento Artigo 9.º do CIVA', 30, 0],
        ]
        output = self.folder / 'vat.xlsx'
        export_vat_data(values, {'000000000': 'Example'}, output)
        summary = pd.read_excel(output, sheet_name='Summary')
        self.assertEqual(summary['VAT Rate (%)'].tolist(), [0, 5, 20])
        self.assertEqual(summary['Taxable Amount (€)'].tolist(), [30, 120, 50])
        self.assertEqual(summary['VAT Amount (€)'].tolist(), [0, 6, 10])
        self.assertIn('Isento Artigo 9.º do CIVA', pd.read_excel(output, sheet_name='Data')['VAT Rate / Exemption'].tolist())
        with self.assertRaises(ValueError):
            export_vat_data(values, {}, self.folder / 'bad.xlsx')
        values[3][2] = 'Unrecognised description'
        with self.assertRaises(ValueError):
            export_vat_data(values, {'000000000': 'Example'}, self.folder / 'bad.xlsx')

    def test_balanced_accounting_rows(self):
        shutil.copyfile(ROOT / 'py_toc_online.py', self.folder / 'py_toc_online.py')
        pd.DataFrame({
            'Reservas': ['DEMO-001', 'DEMO-002'],
            'Date': ['05/01/2025', '07/01/2025'], 'Value': [12.5, 8.75],
        }).to_excel(self.folder / 'reservations_final.xlsx', index=False)
        subprocess.run([sys.executable, str(self.folder / 'py_toc_online.py')],
                       cwd=self.folder, check=True, timeout=60)
        rows = pd.read_excel(self.folder / 'reservations_occ.xlsx', sheet_name='Sheet2')
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows['Débito'].sum(), 21.25)
        self.assertEqual(rows['Crédito'].sum(), 21.25)
        for _, entry in rows.groupby('Número de ordem do lançamento *'):
            self.assertEqual(len(entry), 2)
            self.assertEqual(entry['Débito'].sum(), entry['Crédito'].sum())


if __name__ == '__main__':
    unittest.main()
