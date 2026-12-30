import numpy as np
from src.coverage_scan import windows


def test_observation_and_washout():
    flags = np.zeros((5, 40), dtype='uint8')
    flags[:, 12:29] = 1
    flags[:, 24] = 1 | 4 | 8 | 16
    flags[1, 23] = 0  # missing, never interpreted as a clean week
    flags[2, 25] = 3  # discount
    flags[3, 21] = 4 | 16  # nearby support without a purchase
    flags[4, 12:20] = 0  # only two comparison weeks outside washout
    result = windows(flags)
    assert result['eligible'].tolist() == [1, 0, 0, 0, 0]
    assert result['supported'].tolist() == [1] * 5
    assert result['isolated'].tolist() == [1, 1, 1, 0, 1]
    assert result['observed'][1] == 16


def test_causal_packing_handles_cross_chunk_code_changes():
    import pandas as pd
    from src.profile_raw import audit_causal
    names = ['PRODUCT_ID','STORE_ID','WEEK_NO','display','mailer']
    records = [['01','1','3','0','A'], ['1','1','3','0','A'],
               ['01','1','3','0','A'], ['01','1','3','1','A']]
    frames = [pd.DataFrame(records[i:i+2], columns=names) for i in (0,2)]
    result = audit_causal(frames, {('product','product_id'): {'01'}})
    assert result['exact_duplicate_excess'] == 1
    assert result['repeated_key_excess'] == 2
    assert result['missing_reference_rows']['product.product_id'] == 1
    assert result['distinct']['product_id'] == 2

def test_missing_store_support_disqualifies_window():
    flags = np.ones((1, 40), dtype="uint8")
    flags[:, :12] = flags[:, 29:] = 0
    flags[:, 24] = 5
    scope = np.ones_like(flags, dtype=bool)
    scope[:, 25] = False
    result = windows(flags, scope)
    assert result["eligible"][0] == result["partial"][0] == 0
    assert result["covered"][0] == 16
