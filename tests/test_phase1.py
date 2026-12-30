import hashlib
import json
from zipfile import ZipFile

import numpy
import pandas
import psycopg
import scipy
import sklearn
import sqlalchemy

from src.db_check import check
from src.profile_raw import inventory, profile


def test_driver_and_imports():
    assert psycopg.pq.version() > 0
    assert all(lib.__version__ for lib in [numpy, pandas, scipy, sklearn, sqlalchemy])
    assert callable(check)


def test_streaming_qualification(tmp_path):
    # Synthetic parser fixtures only. No source rows or project findings.
    path = tmp_path / "fixture.zip"
    with ZipFile(path, "w") as z:
        z.writestr("product.csv", "PRODUCT_ID,NAME\n01,NA\n02,\n")
        z.writestr("hh_demographic.csv", "household_key\n01\n")
        z.writestr("transaction_data.csv",
                   "household_key,BASKET_ID,PRODUCT_ID,SALES_VALUE,DAY\n"
                   "01,10,01,-1,1\n01,10,01,-1,1\n02,10,01,0,2\n02,11,03,3,3\n")
        z.writestr("causal_data.csv", "PRODUCT_ID,STORE_ID,WEEK_NO,display,mailer\n01,1,2,0,A\n")
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    with ZipFile(path) as z:
        manifest = inventory(path, z)
        report = profile(z, tmp_path, "utf-8-sig")
    assert before == manifest["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert len(manifest["members"]) == 4
    assert report["purchasing_households_with_demographics"] == 1
    tx = report["tables"]["transaction_data"]
    assert tx["exact_duplicate_excess"] == 1 and tx["repeated_key_excess"] == 2
    assert tx["missing_reference_rows"]["product.product_id"] == 1
    assert tx["distributions"]["sales_value"]["negative"] == 2
    assert tx["distributions"]["sales_value"]["zero"] == 1
    assert report["tables"]["product"]["missing"]["name"] == 1
    assert report["tables"]["causal_data"]["code_counts"]["display"]["0"] == 1
    json.dumps(report, allow_nan=False)

def test_split_chunks_and_discount_signs(tmp_path):
    from src.profile_raw import audit
    frame = pandas.DataFrame([["1", "02", "-1", "0", "0"]],
                             columns=["basket_id", "product_id", "retail_disc",
                                      "coupon_disc", "coupon_match_disc"])
    report = audit("transaction_data", [frame.copy(), frame.copy()], tmp_path, {})
    assert report["discount_sign_patterns"] == {"-00": 2}
    assert report["exact_duplicate_excess"] == 1
    assert not list(tmp_path.iterdir())
