from types import SimpleNamespace

from app.pipeline import _dev_retrieval_query


def test_deposit_query_uses_action_not_offered_amount():
    cfg = SimpleNamespace(APP_ENV="dev", DEV_LLM_PROVIDER="local")
    text = "Điều 1. Tiếp nhận công việc\n1. Bên B phải đặt cọc 3.650.000 đồng để bảo đảm thực hiện hợp đồng lao động."
    labels = ["EMPLOYER_RIGHTS_OBLIGATIONS"]
    first = _dev_retrieval_query(cfg, text, labels)
    assert first == _dev_retrieval_query(cfg, text.replace("3.650.000", "2.450.000"), labels)
    assert first[1] == labels and "biện pháp bảo đảm" in first[0]
    for altered in [text.replace("phải", "không phải"), text+" Trừ khi có thỏa thuận khác."]:
        assert _dev_retrieval_query(cfg, altered, labels)[0] == altered
    cfg.APP_ENV = "eval"
    assert _dev_retrieval_query(cfg, text, labels)[0] == text
