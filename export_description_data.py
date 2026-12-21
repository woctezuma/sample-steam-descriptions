import argparse
import json
import os
import re
from typing import Any, Dict, List, Optional

import steamspypi


def get_app_details_folder() -> str:
    env_folder = os.environ.get('STEAM_API_APPDETAILS_FOLDER')
    if env_folder:
        return env_folder

    return os.path.join('..', 'steam-api', 'data', 'appdetails') + os.sep


def get_app_details_file_name(app_id: int) -> str:
    base_file_name = 'appID_' + str(app_id) + '.json'
    app_details_file_name = get_app_details_folder() + base_file_name

    return app_details_file_name


def load_app_details(app_id: int) -> Dict[str, Any]:
    with open(get_app_details_file_name(app_id), encoding='utf8') as f:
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


def aggregate_game_descriptions_from_steam_data(
    output_filename: Optional[str] = None,
    verbose: bool = True,
) -> Dict[str, Dict[str, Any]]:
    # Code inspired from: https://github.com/woctezuma/steam-api/blob/master/aggregate_game_text_descriptions.py

    print('Aggregating game descriptions into a JSON file')

    if output_filename is None:
        output_filename = get_json_aggregate_file_name()

    aggregate: Dict[str, Dict[str, Any]] = {}

    # Variable used for debugging
    app_id_errors: List[int] = []

    # Label for the text below the banner on the store page.
    game_header_label = 'short_description'
    # Label for the text in the section called 'About the game' on the store page
    game_description_label = 'about_the_game'
    # Label for:
    # - any text ABOVE the section called 'About the game', e.g. an advertisement for another game by the same dev,
    # - a separator, typically: '<br><h1>About the Game</h1>'
    # - the text in the section called 'About the game' on the store page.
    game_detailed_description_label = 'detailed_description'

    for app_id in sorted(get_steamspy_catalog(), key=int):
        try:
            app_details = load_app_details(app_id)
        except FileNotFoundError:
            if verbose:
                print(f'App details not found for appID = {app_id}')
                app_id_errors.append(app_id)
            continue

        try:
            app_name = app_details['name']
        except KeyError:
            if verbose:
                print(f'Name not found for appID = {app_id}')
                app_id_errors.append(app_id)
            continue
        except TypeError:
            if verbose:
                print(f'File empty for appID = {app_id}')
                app_id_errors.append(app_id)
            continue

        try:
            app_type = app_details['type']
        except KeyError:
            if verbose:
                print(f'Missing type for appID = {app_id} ({app_name})')
                app_id_errors.append(app_id)
            continue

        if app_type == 'game':
            try:
                supported_languages = app_details['supported_languages']
            except KeyError:
                if verbose:
                    print(
                        'Missing information regarding language support for appID = {} ({})'.format(
                            app_id,
                            app_name,
                        ),
                    )
                    app_id_errors.append(app_id)
                continue

            parsed_supported_languages = re.split(r'\W+', supported_languages)
            if 'English' in parsed_supported_languages:
                app_header = app_details[game_header_label]
                app_description = app_details[game_description_label]
                app_detailed_description = app_details[game_detailed_description_label]

                if verbose and app_description != app_detailed_description:
                    print(
                        'Descriptions differ for appID = {} ({})'.format(
                            app_id,
                            app_name,
                        ),
                    )

                app_text = (
                    app_header + ' ' + app_description + ' ' + app_detailed_description
                )
                app_text = app_text.strip()

                try:
                    app_genres = [
                        genre['description'] for genre in app_details['genres']
                    ]
                except KeyError:
                    print(
                        'Missing genre description for appID = {} ({})'.format(
                            app_id,
                            app_name,
                        ),
                    )
                    app_genres = []

                try:
                    app_categories = [
                        categorie['description']
                        for categorie in app_details['categories']
                    ]
                except KeyError:
                    print(
                        'Missing categorie description for appID = {} ({})'.format(
                            app_id,
                            app_name,
                        ),
                    )
                    app_categories = []

                if len(app_text) > 0:
                    aggregate[app_id] = {}
                    aggregate[app_id]['name'] = app_name
                    aggregate[app_id]['header'] = app_header
                    aggregate[app_id]['description'] = app_description
                    aggregate[app_id]['detailed_description'] = app_detailed_description
                    aggregate[app_id]['genres'] = app_genres
                    aggregate[app_id]['categories'] = app_categories
            else:
                if verbose:
                    print(
                        'English not supported for appID = {} ({})'.format(
                            app_id,
                            app_name,
                        ),
                    )
                continue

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


def main(use_model_token_delimiters: bool = True) -> None:
    aggregate_game_descriptions_from_steam_data()
    labels = ['header', 'description', 'detailed_description']
    for label in labels:
        concatenate_description_data(
            description_label=label,
            use_model_token_delimiters=use_model_token_delimiters,
        )
    return


if __name__ == '__main__':
    args = parse_args()
    if args.appdetails_folder:
        os.environ['STEAM_API_APPDETAILS_FOLDER'] = args.appdetails_folder
    main(use_model_token_delimiters=not args.no_delimiters)
