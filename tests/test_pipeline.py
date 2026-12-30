from io import StringIO, BytesIO
from zipfile import ZipFile
import subprocess
import pytest
from src.pipeline import check_input, COUNTS, require
from src.source_controls import totals


def test_signed_controls_preserve_tiny_fraction():
    stream = StringIO("hh,b,day,p,q,SALES_VALUE,s,r,t,w,c,m\n"
                      "a,b,1,p,0,0,s,0,0,1,-1,0\n"
                      "a,b,1,q,1,1.000000000000000000000000001,s,-1,0,1,0,-1\n")
    result = totals(stream)
    assert result['negative'] == 1 and result['negative_baskets'] == 0
    assert result['both_zero'] == 1
    assert result['receipts'] == '1.000000000000000000000000001'
    assert result['fractions'] == 1


def test_corrupt_member_fails_before_loading():
    with ZipFile(BytesIO(), "w") as z:
        for name in list(COUNTS)+['guide']:
            z.writestr(name, b'test')
        manifest = {'members':[dict(name=n,bytes=4,sha256='invalid') for n in z.namelist()]}
        with pytest.raises(RuntimeError, match='digest'):
            check_input(z, manifest)


def test_source_scope_and_fail_closed():
    assert len(COUNTS)==8 and sum(COUNTS.values())==39609514
    with pytest.raises(RuntimeError):
        require(False, 'mismatch')


def test_git_exclusions():
    for name in ['.env','credential.dpapi','data/raw/source.zip','exports/detail.csv','service.local.json']:
        assert subprocess.run(['git','check-ignore','-q',name]).returncode == 0
    assert not subprocess.check_output(['git','ls-files','--','*.dpapi','*.csv','*.zip','.env','*.local.json'])
