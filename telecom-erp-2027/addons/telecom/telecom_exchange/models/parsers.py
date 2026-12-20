"""Lecture des fichiers d'échange : détection du format et conversion en lignes {colonne: valeur texte}.

Aucune connaissance d'un format métier ici : seulement CSV, XLSX, XML et JSON génériques.
"""
import csv
import io
import json
from datetime import date, datetime

from lxml import etree

FORMATS = [('csv', 'CSV'), ('xlsx', 'XLSX'), ('xml', 'XML'), ('json', 'JSON')]
CSV_DELIMITERS = ';,\t|'
ENCODINGS = ('utf-8-sig', 'cp1252')


class ParseError(ValueError):
    pass


def detect_format(content, filename=''):
    head = content[:512].lstrip()
    if content[:4] == b'PK\x03\x04':
        return 'xlsx'
    if head.startswith(b'\xef\xbb\xbf'):
        head = head[3:].lstrip()
    if head[:1] == b'<':
        return 'xml'
    if head[:1] in (b'{', b'['):
        return 'json'
    extension = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
    if extension in ('xls', 'xlsm', 'xlsx'):
        return 'xlsx'
    return 'csv'


def _text(value):
    if value is None:
        return ''
    if isinstance(value, datetime):
        return value.strftime('%Y-%m-%d %H:%M:%S') if value.time() != datetime.min.time() \
            else value.strftime('%Y-%m-%d')
    if isinstance(value, date):
        return value.strftime('%Y-%m-%d')
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _decode(content, encoding=None):
    for candidate in ([encoding] if encoding else []) + list(ENCODINGS):
        try:
            return content.decode(candidate)
        except (UnicodeDecodeError, LookupError):
            continue
    raise ParseError('encodage du fichier non reconnu (UTF-8 ou Windows-1252 attendus)')


def _rows_from_table(table, header_row):
    """table : liste de lignes (listes de valeurs). Retourne (colonnes, [(n° de ligne, {colonne: texte})])."""
    if len(table) < header_row:
        raise ParseError(f'ligne d’en-tête {header_row} absente')
    columns = [_text(value) for value in table[header_row - 1]]
    if not any(columns):
        raise ParseError('ligne d’en-tête vide')
    if len(set(c for c in columns if c)) != len([c for c in columns if c]):
        raise ParseError('colonnes en double dans l’en-tête')
    rows = []
    for number, values in enumerate(table[header_row:], start=header_row + 1):
        texts = [_text(value) for value in values]
        if not any(texts):
            continue
        rows.append((number, {column: (texts[i] if i < len(texts) else '')
                              for i, column in enumerate(columns) if column}))
    return [c for c in columns if c], rows


def parse_csv(content, encoding=None, delimiter=None, header_row=1):
    text = _decode(content, encoding)
    if not delimiter:
        try:
            delimiter = csv.Sniffer().sniff(text[:4096], delimiters=CSV_DELIMITERS).delimiter
        except csv.Error:
            delimiter = ';'
    table = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    return _rows_from_table(table, header_row)


def parse_xlsx(content, header_row=1):
    import openpyxl  # noqa: PLC0415 – dépendance d'Odoo, chargée seulement pour ce format
    try:
        workbook = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception as error:  # noqa: BLE001 – tout fichier illisible devient une erreur de lecture
        raise ParseError(f'classeur illisible : {error}') from error
    sheet = workbook.worksheets[0]
    table = [list(row) for row in sheet.iter_rows(values_only=True)]
    workbook.close()
    return _rows_from_table(table, header_row)


def _flatten(record, prefix=''):
    flat = {}
    for key, value in record.items():
        name = f'{prefix}{key}'
        if isinstance(value, dict):
            flat.update(_flatten(value, f'{name}.'))
        elif isinstance(value, list):
            flat[name] = json.dumps(value, ensure_ascii=False)
        else:
            flat[name] = _text(value) if not isinstance(value, bool) else ('1' if value else '0')
    return flat


def _columns(records):
    columns = []
    for record in records:
        for key in record:
            if key not in columns:
                columns.append(key)
    return columns


def parse_json(content, record_path=None):
    try:
        data = json.loads(_decode(content))
    except json.JSONDecodeError as error:
        raise ParseError(f'JSON invalide : {error}') from error
    for key in (record_path or '').split('.') if record_path else []:
        if not isinstance(data, dict) or key not in data:
            raise ParseError(f'chemin « {record_path} » absent du fichier')
        data = data[key]
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
        raise ParseError('une liste d’objets est attendue')
    records = [_flatten(item) for item in data]
    return _columns(records), [(number, record) for number, record in enumerate(records, start=1)]


def parse_xml(content, record_path=None):
    # Pas d'entités externes ni d'accès réseau : un fichier reçu ne doit rien pouvoir charger.
    parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)
    try:
        root = etree.fromstring(content, parser=parser)
    except etree.XMLSyntaxError as error:
        raise ParseError(f'XML invalide : {error}') from error
    elements = list(root.iter(record_path)) if record_path else list(root)
    records = []
    for element in elements:
        if not isinstance(element.tag, str):
            continue
        record = {f'@{name}': _text(value) for name, value in element.attrib.items()}
        for child in element:
            if isinstance(child.tag, str):
                record[etree.QName(child).localname] = _text(child.text)
        records.append(record)
    return _columns(records), [(number, record) for number, record in enumerate(records, start=1)]


def parse(content, file_format, encoding=None, delimiter=None, header_row=1, record_path=None):
    if file_format == 'csv':
        return parse_csv(content, encoding, delimiter, header_row)
    if file_format == 'xlsx':
        return parse_xlsx(content, header_row)
    if file_format == 'json':
        return parse_json(content, record_path)
    if file_format == 'xml':
        return parse_xml(content, record_path)
    raise ParseError(f'format « {file_format} » non pris en charge')
