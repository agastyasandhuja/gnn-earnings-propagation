"""Acquire two bounded public official archives directly into the project."""
import datetime as dt
import hashlib
import io
import json
import urllib.request
import zipfile
from pathlib import Path

OUT=Path(__file__).resolve().parents[1]/'data/acquired/fixed_account_factor_diagnostic_20261126'
SOURCES={'ff5.zip':'https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_5_Factors_2x3_CSV.zip',
         'mom.zip':'https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Momentum_Factor_CSV.zip'}


def main():
    OUT.mkdir(exist_ok=True)
    records=[]
    for name,url in SOURCES.items():
        request=urllib.request.Request(url,headers={'User-Agent':'gnn-earnings-propagation academic research'})
        with urllib.request.urlopen(request,timeout=40) as response:
            if response.geturl()!=url: raise ValueError('Unexpected source redirect')
            payload=response.read(2_000_001)
            if len(payload)>2_000_000: raise ValueError('Source exceeds fixed bound')
            record=dict(name=name,url=url,at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),status=response.status,
                        headers=dict(response.headers),sha256=hashlib.sha256(payload).hexdigest(),bytes=len(payload))
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            if len(archive.infolist())!=1 or archive.infolist()[0].file_size>4_000_000: raise ValueError('Unexpected archive')
            record['member']=archive.namelist()[0]
        with (OUT/name).open('xb') as stream: stream.write(payload)
        records.append(record)
        (OUT/(name+'.receipt.json')).write_text(json.dumps(record,indent=2)+'\n')
    (OUT/'source_manifest.json').write_text(json.dumps(records,indent=2)+'\n')
    print(json.dumps([{k:r[k] for k in ('name','bytes','member','sha256')} for r in records],indent=2))


if __name__=='__main__': main()
