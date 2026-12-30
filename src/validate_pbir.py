"""Validate enhanced report definitions against Microsoft's schema set, without sharing report files."""
import json
import os
from pathlib import Path
from urllib.parse import urljoin

import jsonschema
from referencing import Registry,Resource
from referencing.jsonschema import DRAFT7

CACHE=Path(os.environ['LOCALAPPDATA'])/'RetailLens/schemas'
PREFIX='https://developer.microsoft.com/json-schemas/fabric/'


def retrieve(url):
    if not url.startswith(PREFIX) or '..' in url:
        raise ValueError('Unexpected schema location')
    path=CACHE/url[len(PREFIX):]
    if not path.exists():
        import requests
        response=requests.get(url,timeout=30)
        response.raise_for_status()
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(response.content)
    return Resource.from_contents(json.loads(path.read_bytes()),default_specification=DRAFT7)


def main():
    registry=Registry(retrieve=retrieve)
    files=sorted(Path('powerbi/RetailLens.Report/definition').rglob('*.json'))
    errors=set()
    for path in files:
        record=json.loads(path.read_bytes())
        url=record['$schema']
        doc=retrieve(url).contents
        doc['$id']=url
        validator=jsonschema.validators.validator_for(doc)(doc,registry=registry)
        for err in validator.iter_errors(record):
            errors.add((path.name,err.json_path,err.message[:150]))
    if errors:
        raise ValueError(sorted(errors)[:10])
    print(len(files),'PBIR definitions passed')


if __name__=='__main__':
    main()