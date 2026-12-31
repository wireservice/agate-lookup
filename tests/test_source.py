from tempfile import TemporaryDirectory
from unittest.mock import patch

import agate
import requests

import agatelookup


class TestSource(agate.AgateTestCase):
    def setUp(self):
        self.source = agatelookup.Source()

    def test_get_metadata(self):
        meta = self.source.get_metadata('usps', 'state')

        self.assertIn('Census Bureau', meta['sources'][0])

    def test_get_table(self):
        table = self.source.get_table('usps', 'state')

        self.assertColumnNames(table, ['usps', 'state'])
        self.assertColumnTypes(table, [agate.Text, agate.Text])
        self.assertSequenceEqual(table.row_names[:2], ['AL', 'AK'])

    def test_get_table_multiple_keys(self):
        table = self.source.get_table(['year', 'month'], 'cpi.sa')
        print(table)

        self.assertColumnNames(table, ['year', 'month', 'cpi'])
        self.assertColumnTypes(table, [agate.Text, agate.Text, agate.Number])
        self.assertSequenceEqual(table.row_names[:2], [('1947', '1'), ('1947', '2')])

    @patch('requests.get')
    def test_http_errors_preserve_cached_files(self, get):
        with TemporaryDirectory() as cache:
            source = agatelookup.Source(cache=cache)
            metadata = 'columns: {usps: {type: Text}, state: {type: Text}}'
            csv = 'usps,state\nAK,Alaska\n'
            source._write_cache('usps/state.csv.yml', metadata)
            source._write_cache('usps/state.csv', csv)

            get.side_effect = requests.ConnectionError
            source_meta = source.get_metadata('usps', 'state')
            get.side_effect = None
            for status in (404, 503):
                response = requests.Response()
                response.status_code = status
                response._content = b'error page'
                get.return_value = response

                with self.assertRaises(requests.HTTPError):
                    source.get_metadata('usps', 'state')
                with patch.object(source, 'get_metadata', return_value=source_meta):
                    with self.assertRaises(requests.HTTPError):
                        source.get_table('usps', 'state')

            get.side_effect = requests.ConnectionError
            table = source.get_table('usps', 'state')
            self.assertEqual(table.rows['AK']['state'], 'Alaska')
