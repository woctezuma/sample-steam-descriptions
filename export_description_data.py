import argparse
import json
import os
import re
from typing import Any, Dict, List, Optional

import steamspypi

# Label for the text below the banner on the store page.
GAME_HEADER_LABEL = 'short_description'
# Label for the text in the section called 'About the game' on the store page.
GAME_DESCRIPTION_LABEL = 'about_the_game'
# Label for:
# - any text ABOVE the section called 'About the game', e.g. an advertisement for another game by the same dev,
# - a separator, typically: '<br><h1>About the Game</h1>'
# - the text in the section called 'About the game' on the store page.
GAME_DETAILED_DESCRIPTION_LABEL = 'detailed_description'


def get_app_details_folder(appdetails_folder: Optional[str] = None) -> str:
    if appdetails_folder:
        return appdetails_folder

    env_folder = os.environ.get('STEAM_API_APPDETAILS_FOLDER')
    if env_folder:
        return env_folder

    return os.path.join('..', 'steam-api', 'data', 'appdetails')


def get_app_details_file_name(
    app_id: int,
    appdetails_folder: Optional[str] = None,
) -> str:
    base_file_name = 'appID_' + str(app_id) + '.json'

    return os.path.join(
        get_app_details_folder(appdetails_folder),
        base_file_name,
    )


def load_app_details(
    app_id: int,
    appdetails_folder: Optional[str] = None,
) -> Any:
    with open(
        get_app_details_file_name(app_id, appdetails_folder),
        encoding='utf8',
    ) as f:
        app_details = json.load(f)

    return app_details


def get_steamspy_catalog() -> set[int]:
    steamspy_data = steamspypi.load()
    steamspy_catalog = {int(app_id) for app_id in steamspy_data}

    return steamspy_catalog


def get_data_folder() -> str:
    data_folder = 'data/'

    return data_folder


def get_json_aggregate_file_name() -> str:
    aggregate_file_name = get_data_folder() + 'aggregate.json'

    return aggregate_file_name


def get_txt_output_file_name(description_label: Optional[str] = None) -> str:
    if description_label is None:
        description_label = 'description'

    output_text_file_name = (
        get_data_folder() + 'concatenated_store_' + description_label + 's.txt'
    )

    return output_text_file_name


def supports_english(supported_languages: str) -> bool:
    return 'English' in re.split(r'\W+', supported_languages)


def _record_error(
    app_id_errors: List[int],
    app_id: int,
    verbose: bool,
    message: str,
) -> None:
    app_id_errors.append(app_id)
    if verbose:
        print(message)


def _warn(verbose: bool, message: str) -> None:
    if verbose:
        print(message)


def _get_description_fields(
    app_id: int,
    app_name: str,
    app_details: Dict[str, Any],
    verbose: bool,
    app_id_errors: List[int],
) -> Optional[tuple[str, str, str]]:
    try:
        fields = (
            app_details[GAME_HEADER_LABEL],
            app_details[GAME_DESCRIPTION_LABEL],
            app_details[GAME_DETAILED_DESCRIPTION_LABEL],
        )
    except KeyError:
        _record_error(
            app_id_errors,
            app_id,
            verbose,
            f'Missing description for appID = {app_id} ({app_name})',
        )
        return None

    if verbose and fields[1] != fields[2]:
        print(f'Descriptions differ for appID = {app_id} ({app_name})')

    return fields


def _get_game_name(
    app_id: int,
    app_details: Any,
    verbose: bool,
    app_id_errors: List[int],
) -> Optional[str]:
    if not isinstance(app_details, dict):
        _record_error(
            app_id_errors,
            app_id,
            verbose,
            f'Invalid app details for appID = {app_id}',
        )
        return None

    try:
        app_name = app_details['name']
    except KeyError:
        _record_error(
            app_id_errors,
            app_id,
            verbose,
            f'Name not found for appID = {app_id}',
        )
        return None

    try:
        app_type = app_details['type']
    except KeyError:
        _record_error(
            app_id_errors,
            app_id,
            verbose,
            f'Missing type for appID = {app_id} ({app_name})',
        )
        return None

    if app_type != 'game':
        return None

    return app_name


def _is_english_game(
    app_id: int,
    app_name: str,
    app_details: Dict[str, Any],
    verbose: bool,
    app_id_errors: List[int],
) -> bool:
    try:
        supported_languages = app_details['supported_languages']
    except KeyError:
        _record_error(
            app_id_errors,
            app_id,
            verbose,
            'Missing information regarding language support for appID = {} ({})'.format(
                app_id,
                app_name,
            ),
        )
        return False

    if not supports_english(supported_languages):
        _warn(verbose, f'English not supported for appID = {app_id} ({app_name})')
        return False

    return True


def _get_genres(
    app_details: Dict[str, Any],
    app_id: int,
    app_name: str,
    verbose: bool,
) -> List[str]:
    try:
        return [genre['description'] for genre in app_details['genres']]
    except KeyError:
        _warn(verbose, f'Missing genre description for appID = {app_id} ({app_name})')
        return []


def _get_categories(
    app_details: Dict[str, Any],
    app_id: int,
    app_name: str,
    verbose: bool,
) -> List[str]:
    try:
        return [
            category['description'] for category in app_details['categories']
        ]
    except KeyError:
        _warn(verbose, f'Missing category description for appID = {app_id} ({app_name})')
        return []


def parse_app_details(
    app_id: int,
    app_details: Any,
    verbose: bool = True,
    app_id_errors: Optional[List[int]] = None,
) -> Optional[Dict[str, Any]]:
    if app_id_errors is None:
        app_id_errors = []

    app_name = _get_game_name(app_id, app_details, verbose, app_id_errors)
    if app_name is None:
        return None

    if not _is_english_game(app_id, app_name, app_details, verbose, app_id_errors):
        return None

    fields = _get_description_fields(
        app_id,
        app_name,
        app_details,
        verbose,
        app_id_errors,
    )
    if fields is None:
        return None

    app_header, app_description, app_detailed_description = fields

    if not (app_header + app_description + app_detailed_description).strip():
        return None

    return {
        'name': app_name,
        'header': app_header,
        'description': app_description,
        'detailed_description': app_detailed_description,
        'genres': _get_genres(app_details, app_id, app_name, verbose),
        'categories': _get_categories(app_details, app_id, app_name, verbose),
    }


def aggregate_game_descriptions_from_steam_data(
    output_filename: Optional[str] = None,
    verbose: bool = True,
    appdetails_folder: Optional[str] = None,
) -> Dict[str, Dict[str, Any]]:
    # Code inspired from: https://github.com/woctezuma/steam-api/blob/master/aggregate_game_text_descriptions.py

    print('Aggregating game descriptions into a JSON file')

    if output_filename is None:
        output_filename = get_json_aggregate_file_name()

    aggregate: Dict[str, Dict[str, Any]] = {}

    # Variable used for debugging
    app_id_errors: List[int] = []

    for app_id in sorted(get_steamspy_catalog()):
        try:
            app_details = load_app_details(app_id, appdetails_folder)
        except FileNotFoundError:
            _record_error(
                app_id_errors,
                app_id,
                verbose,
                f'App details not found for appID = {app_id}',
            )
            continue

        entry = parse_app_details(app_id, app_details, verbose, app_id_errors)
        if entry is not None:
            aggregate[str(app_id)] = entry

    if verbose:
        print(
            '\nList of appIDs which were associated with erroneous or incomplete JSON app details:\n',
        )
        print(app_id_errors)

    with open(output_filename, 'w', encoding='utf8') as f:
        json.dump(aggregate, f)

    return aggregate


def get_line_separator() -> str:
    line_separator = '\n'

    return line_separator


def trim_description_content(description_content: str) -> str:
    # Remove empty lines

    line_separator = get_line_separator()

    description_content_chunks = [
        line.strip()
        for line in description_content.split(line_separator)
        if len(line.strip()) > 0
    ]

    trimmed_description_content = line_separator.join(description_content_chunks)

    return trimmed_description_content


def get_model_token_start() -> str:
    model_token_start = '<|startoftext|>'

    return model_token_start


def get_model_token_end() -> str:
    model_token_end = '<|endoftext|>'

    return model_token_end


def concatenate_description_data(
    output_file_name: Optional[str] = None,
    aggregate: Optional[Dict[str, Dict[str, Any]]] = None,
    description_label: Optional[str] = None,
    use_model_token_delimiters: bool = True,
    remove_empty_lines: bool = True,
) -> None:
    print('Concatenating game descriptions into a TXT file')

    if aggregate is None:
        input_filename = get_json_aggregate_file_name()

        with open(input_filename, encoding='utf8') as f:
            aggregate = json.load(f)

    if description_label is None:
        # The label can be: i) 'header', ii) 'description', iii) 'detailed_description'.
        description_label = 'description'

    if output_file_name is None:
        output_file_name = get_txt_output_file_name(description_label)

    store_descriptions: List[str] = []

    for app_id in sorted(aggregate.keys(), key=int):
        description_content = aggregate[app_id][description_label]

        if remove_empty_lines:
            trimmed_description_content = trim_description_content(description_content)
        else:
            trimmed_description_content = description_content

        if len(trimmed_description_content) > 0:
            store_descriptions.append(trimmed_description_content)

    if use_model_token_delimiters:
        description_separator = (
            get_model_token_end() + get_line_separator() + get_model_token_start()
        )
    else:
        description_separator = get_line_separator()

    concatenated_store_descriptions = description_separator.join(store_descriptions)

    if use_model_token_delimiters:
        concatenated_store_descriptions = (
            get_model_token_start()
            + concatenated_store_descriptions
            + get_model_token_end()
        )

    with open(output_file_name, 'w', encoding='utf8') as f:
        print(concatenated_store_descriptions, file=f)

    return


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description='Aggregate and concatenate Steam store descriptions.',
    )
    parser.add_argument(
        '--no-delimiters',
        action='store_true',
        help='Do not wrap descriptions with GPT-2 model token delimiters.',
    )
    parser.add_argument(
        '--label',
        choices=['header', 'description', 'detailed_description'],
        default=None,
        help='Which description field to concatenate (default: all three).',
    )
    parser.add_argument(
        '--appdetails-folder',
        default=None,
        help='Path to the appdetails folder (overrides STEAM_API_APPDETAILS_FOLDER env var).',
    )
    return parser.parse_args()


def main(
    use_model_token_delimiters: bool = True,
    label: Optional[str] = None,
    appdetails_folder: Optional[str] = None,
) -> None:
    aggregate_game_descriptions_from_steam_data(
        appdetails_folder=appdetails_folder,
    )

    labels = ['header', 'description', 'detailed_description']
    if label is not None:
        labels = [label]

    for description_label in labels:
        concatenate_description_data(
            description_label=description_label,
            use_model_token_delimiters=use_model_token_delimiters,
        )


if __name__ == '__main__':
    args = parse_args()
    main(
        use_model_token_delimiters=not args.no_delimiters,
        label=args.label,
        appdetails_folder=args.appdetails_folder,
    )
