import os
import tempfile
import unittest
from unittest.mock import patch

import export_description_data as edd


class TestTrimDescriptionContent(unittest.TestCase):
    def test_removes_empty_lines(self):
        content = 'line1\n\nline2\n   \nline3'
        result = edd.trim_description_content(content)
        self.assertEqual(result, 'line1\nline2\nline3')

    def test_strips_whitespace(self):
        content = '  hello  \n  world  '
        result = edd.trim_description_content(content)
        self.assertEqual(result, 'hello\nworld')

    def test_empty_string(self):
        self.assertEqual(edd.trim_description_content(''), '')

    def test_only_empty_lines(self):
        self.assertEqual(edd.trim_description_content('\n\n  \n'), '')


class TestModelTokens(unittest.TestCase):
    def test_token_start(self):
        self.assertEqual(edd.get_model_token_start(), '<|startoftext|>')

    def test_token_end(self):
        self.assertEqual(edd.get_model_token_end(), '<|endoftext|>')


class TestGetTxtOutputFileName(unittest.TestCase):
    def test_default_label(self):
        result = edd.get_txt_output_file_name()
        self.assertIn('concatenated_store_descriptions.txt', result)

    def test_custom_label(self):
        result = edd.get_txt_output_file_name('header')
        self.assertIn('concatenated_store_headers.txt', result)

    def test_detailed_description_label(self):
        result = edd.get_txt_output_file_name('detailed_description')
        self.assertIn('concatenated_store_detailed_descriptions.txt', result)


class TestGetAppDetailsFolder(unittest.TestCase):
    def test_env_var_override(self):
        with patch.dict(os.environ, {'STEAM_API_APPDETAILS_FOLDER': '/custom/path/'}):
            self.assertEqual(edd.get_app_details_folder(), '/custom/path/')

    def test_default_fallback(self):
        with patch.dict(os.environ, {}, clear=True):
            result = edd.get_app_details_folder()
            self.assertIn('appdetails', result)


class TestGetAppDetailsFileName(unittest.TestCase):
    def test_file_name_format(self):
        with patch.object(edd, 'get_app_details_folder', return_value='/data/'):
            result = edd.get_app_details_file_name(123)
            self.assertEqual(result, '/data/appID_123.json')


class TestConcatenateDescriptionData(unittest.TestCase):
    def _make_aggregate(self):
        return {
            '1': {
                'header': 'Header One',
                'description': 'Description One',
                'detailed_description': 'Detailed One',
            },
            '2': {
                'header': 'Header Two',
                'description': 'Description Two\n\nWith gap',
                'detailed_description': 'Detailed Two',
            },
        }

    def test_concatenate_with_delimiters(self):
        aggregate = self._make_aggregate()
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            output_path = f.name
        try:
            edd.concatenate_description_data(
                output_file_name=output_path,
                aggregate=aggregate,
                description_label='description',
                use_model_token_delimiters=True,
            )
            with open(output_path, encoding='utf8') as f:
                content = f.read()
            self.assertTrue(content.startswith('<|startoftext|>'))
            self.assertTrue(content.rstrip('\n').endswith('<|endoftext|>'))
            self.assertIn('Description One', content)
            self.assertIn('Description Two', content)
            self.assertNotIn('\n\n', content)
        finally:
            os.unlink(output_path)

    def test_concatenate_without_delimiters(self):
        aggregate = self._make_aggregate()
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            output_path = f.name
        try:
            edd.concatenate_description_data(
                output_file_name=output_path,
                aggregate=aggregate,
                description_label='header',
                use_model_token_delimiters=False,
            )
            with open(output_path, encoding='utf8') as f:
                content = f.read()
            self.assertNotIn('<|startoftext|>', content)
            self.assertIn('Header One', content)
            self.assertIn('Header Two', content)
        finally:
            os.unlink(output_path)


class TestParseArgs(unittest.TestCase):
    def test_default_args(self):
        with patch('sys.argv', ['prog']):
            args = edd.parse_args()
            self.assertFalse(args.no_delimiters)
            self.assertIsNone(args.label)
            self.assertIsNone(args.appdetails_folder)

    def test_no_delimiters_flag(self):
        with patch('sys.argv', ['prog', '--no-delimiters']):
            args = edd.parse_args()
            self.assertTrue(args.no_delimiters)

    def test_appdetails_folder_arg(self):
        with patch('sys.argv', ['prog', '--appdetails-folder', '/my/path/']):
            args = edd.parse_args()
            self.assertEqual(args.appdetails_folder, '/my/path/')


if __name__ == '__main__':
    unittest.main()
