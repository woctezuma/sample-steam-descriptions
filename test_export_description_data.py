import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import export_description_data as edd


def make_app_details():
    return {
        'name': 'Game One',
        'type': 'game',
        'supported_languages': 'English<strong>*</strong>French',
        'short_description': 'Header One',
        'about_the_game': 'Description One',
        'detailed_description': 'Detailed One',
        'genres': [{'description': 'Indie'}],
        'categories': [{'description': 'Single-player'}],
    }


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


class TestSupportsEnglish(unittest.TestCase):
    def test_english_in_html_list(self):
        self.assertTrue(edd.supports_english('French,English<strong>*</strong>'))

    def test_no_english(self):
        self.assertFalse(edd.supports_english('French,German'))

    def test_substring_does_not_match(self):
        self.assertFalse(edd.supports_english('OldEnglish'))

    def test_case_sensitive(self):
        self.assertFalse(edd.supports_english('english'))


class TestGetAppDetailsFolder(unittest.TestCase):
    def test_explicit_folder_overrides_env_var(self):
        with patch.dict(os.environ, {'STEAM_API_APPDETAILS_FOLDER': '/env/path'}):
            self.assertEqual(edd.get_app_details_folder('/explicit/path'), '/explicit/path')

    def test_env_var_override_without_trailing_separator(self):
        with patch.dict(os.environ, {'STEAM_API_APPDETAILS_FOLDER': '/custom/path'}):
            self.assertEqual(edd.get_app_details_folder(), '/custom/path')

    def test_default_fallback(self):
        with patch.dict(os.environ, {}, clear=True):
            result = edd.get_app_details_folder()
            self.assertEqual(result, os.path.join('..', 'steam-api', 'data', 'appdetails'))


class TestGetAppDetailsFileName(unittest.TestCase):
    def test_file_name_format(self):
        with patch.object(edd, 'get_app_details_folder', return_value='/data'):
            result = edd.get_app_details_file_name(123)
            self.assertEqual(result, os.path.join('/data', 'appID_123.json'))

    def test_folder_without_trailing_separator(self):
        result = edd.get_app_details_file_name(123, '/data')
        self.assertEqual(result, os.path.join('/data', 'appID_123.json'))


class TestLoadAppDetails(unittest.TestCase):
    def test_loads_json_from_folder_without_trailing_separator(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = os.path.join(tmp_dir, 'appID_123.json')
            with open(file_path, 'w', encoding='utf8') as f:
                json.dump({'name': 'Game One'}, f)
            result = edd.load_app_details(123, tmp_dir)
            self.assertEqual(result, {'name': 'Game One'})


class TestParseAppDetails(unittest.TestCase):
    def test_valid_game(self):
        entry = edd.parse_app_details(1, make_app_details(), verbose=False)
        self.assertEqual(
            entry,
            {
                'name': 'Game One',
                'header': 'Header One',
                'description': 'Description One',
                'detailed_description': 'Detailed One',
                'genres': ['Indie'],
                'categories': ['Single-player'],
            },
        )

    def test_non_dict_details(self):
        errors = []
        entry = edd.parse_app_details(1, [], verbose=False, app_id_errors=errors)
        self.assertIsNone(entry)
        self.assertEqual(errors, [1])

    def test_missing_name(self):
        details = make_app_details()
        del details['name']
        errors = []
        entry = edd.parse_app_details(1, details, verbose=False, app_id_errors=errors)
        self.assertIsNone(entry)
        self.assertEqual(errors, [1])

    def test_missing_type(self):
        details = make_app_details()
        del details['type']
        errors = []
        entry = edd.parse_app_details(1, details, verbose=False, app_id_errors=errors)
        self.assertIsNone(entry)
        self.assertEqual(errors, [1])

    def test_non_game_type_is_skipped_without_error(self):
        details = make_app_details()
        details['type'] = 'dlc'
        errors = []
        entry = edd.parse_app_details(1, details, verbose=False, app_id_errors=errors)
        self.assertIsNone(entry)
        self.assertEqual(errors, [])

    def test_missing_supported_languages(self):
        details = make_app_details()
        del details['supported_languages']
        errors = []
        entry = edd.parse_app_details(1, details, verbose=False, app_id_errors=errors)
        self.assertIsNone(entry)
        self.assertEqual(errors, [1])

    def test_non_english_is_skipped_without_error(self):
        details = make_app_details()
        details['supported_languages'] = 'French,German'
        errors = []
        entry = edd.parse_app_details(1, details, verbose=False, app_id_errors=errors)
        self.assertIsNone(entry)
        self.assertEqual(errors, [])

    def test_missing_description_field(self):
        details = make_app_details()
        del details['about_the_game']
        errors = []
        entry = edd.parse_app_details(1, details, verbose=False, app_id_errors=errors)
        self.assertIsNone(entry)
        self.assertEqual(errors, [1])

    def test_missing_genres_and_categories_default_to_empty(self):
        details = make_app_details()
        del details['genres']
        del details['categories']
        entry = edd.parse_app_details(1, details, verbose=False)
        self.assertEqual(entry['genres'], [])
        self.assertEqual(entry['categories'], [])

    def test_empty_descriptions_are_skipped_without_error(self):
        details = make_app_details()
        details['short_description'] = ''
        details['about_the_game'] = '  '
        details['detailed_description'] = ''
        errors = []
        entry = edd.parse_app_details(1, details, verbose=False, app_id_errors=errors)
        self.assertIsNone(entry)
        self.assertEqual(errors, [])

    def test_errors_recorded_and_silent_when_not_verbose(self):
        errors = []
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            entry = edd.parse_app_details(1, None, verbose=False, app_id_errors=errors)
        self.assertIsNone(entry)
        self.assertEqual(errors, [1])
        self.assertEqual(stdout.getvalue(), '')


class TestAggregateGameDescriptionsFromSteamData(unittest.TestCase):
    def test_aggregate_end_to_end(self):
        details_by_app_id = {
            1: make_app_details(),
            3: dict(make_app_details(), type='dlc'),
        }
        calls = []

        def fake_load(app_id, appdetails_folder=None):
            calls.append((app_id, appdetails_folder))
            if app_id == 2:
                raise FileNotFoundError
            return details_by_app_id[app_id]

        with tempfile.TemporaryDirectory() as tmp_dir:
            output_path = os.path.join(tmp_dir, 'aggregate.json')
            with (
                patch.object(edd, 'get_steamspy_catalog', return_value={1, 2, 3}),
                patch.object(edd, 'load_app_details', side_effect=fake_load),
                redirect_stdout(io.StringIO()),
            ):
                aggregate = edd.aggregate_game_descriptions_from_steam_data(
                    output_filename=output_path,
                    verbose=False,
                    appdetails_folder='/appdetails',
                )
            with open(output_path, encoding='utf8') as f:
                written = json.load(f)

        self.assertEqual(sorted(aggregate.keys()), ['1'])
        self.assertEqual(aggregate['1']['name'], 'Game One')
        self.assertEqual(written, aggregate)
        self.assertEqual(
            calls,
            [(1, '/appdetails'), (2, '/appdetails'), (3, '/appdetails')],
        )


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
            with redirect_stdout(io.StringIO()):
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
            with redirect_stdout(io.StringIO()):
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


class TestMain(unittest.TestCase):
    def test_default_processes_all_labels(self):
        with (
            patch.object(edd, 'aggregate_game_descriptions_from_steam_data') as mock_aggregate,
            patch.object(edd, 'concatenate_description_data') as mock_concatenate,
        ):
            edd.main()
        mock_aggregate.assert_called_once_with(appdetails_folder=None)
        self.assertEqual(mock_concatenate.call_count, 3)
        labels = [call.kwargs['description_label'] for call in mock_concatenate.call_args_list]
        self.assertEqual(labels, ['header', 'description', 'detailed_description'])

    def test_single_label_and_folder_are_forwarded(self):
        with (
            patch.object(edd, 'aggregate_game_descriptions_from_steam_data') as mock_aggregate,
            patch.object(edd, 'concatenate_description_data') as mock_concatenate,
        ):
            edd.main(label='header', appdetails_folder='/appdetails')
        mock_aggregate.assert_called_once_with(appdetails_folder='/appdetails')
        mock_concatenate.assert_called_once_with(
            description_label='header',
            use_model_token_delimiters=True,
        )

    def test_no_delimiters_is_forwarded(self):
        with (
            patch.object(edd, 'aggregate_game_descriptions_from_steam_data'),
            patch.object(edd, 'concatenate_description_data') as mock_concatenate,
        ):
            edd.main(use_model_token_delimiters=False, label='description')
        mock_concatenate.assert_called_once_with(
            description_label='description',
            use_model_token_delimiters=False,
        )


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

    def test_label_arg(self):
        with patch('sys.argv', ['prog', '--label', 'header']):
            args = edd.parse_args()
            self.assertEqual(args.label, 'header')

    def test_appdetails_folder_arg(self):
        with patch('sys.argv', ['prog', '--appdetails-folder', '/my/path']):
            args = edd.parse_args()
            self.assertEqual(args.appdetails_folder, '/my/path')


if __name__ == '__main__':
    unittest.main()
