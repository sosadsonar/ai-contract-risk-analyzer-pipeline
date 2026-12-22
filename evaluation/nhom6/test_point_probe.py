from types import SimpleNamespace as Row

import pytest
from point_probe import choose, coverage, trial


def law():
    def node(key, path, text):
        return Row(
            document_id="D",
            article="9",
            version="v",
            clause="3",
            point=path[-1] if len(path) == 4 else None,
            parent_path=path,
            content=text,
            citation_id=key,
        )

    root = ("D", "9", "3")
    return {
        "parent": node("parent", root, "Tiền lương làm thêm giờ"),
        "red": node("red", root + ("z",), "Vào ngày thường"),
        "gold": node("gold", root + ("x",), "Ngày nghỉ hằng tuần"),
        "blue": node("blue", root + ("y",), "Ngày nghỉ lễ, tết"),
    }


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Tiền làm thêm vào ngày làm việc bình thường.", "red"),
        ("Trả lương làm thêm ngày nghỉ hàng tuần.", "gold"),
        ("Lương làm thêm ngày lễ.", "blue"),
        ("Tiền làm thêm ngày lễ và ngày thường.", None),
        ("Lương làm thêm không phải vào ngày thường.", None),
        ("Làm thêm ngày thường, chưa rõ tiền trả.", None),
        ("Lương ngày thường.", None),
        ("Lương làm thêm 150%.", None),
        ("Không làm thêm ngày thường, lương giữ nguyên.", None),
        ("Tiền lương làm thêm 2 giờ ban đêm vào ngày thường.", None),
    ],
)
def test_overtime(text, expected):
    assert choose(text, ["parent"], law()) == expected


def test_family_filters_and_ambiguity():
    text = "Lương làm thêm ngày thường."
    for field, value in [("version", "v2"), ("document_id", "B"), ("article", "11"), ("clause", "2"), ("parent_path", ("B", "9", "3", "z"))]:
        nodes = law()
        setattr(nodes["red"], field, value)
        assert choose(text, ["parent"], nodes) is None
    nodes = law()
    nodes["blue"].content = "Ngày thường"
    assert choose(text, ["parent"], nodes) is None
    assert choose(text, ["parent", "red"], law()) is None
    assert choose(text, ["parent", "gold"], law()) is None


def test_leave():
    nodes = law()
    nodes["parent"].content = "Nghỉ hằng năm, hưởng nguyên lương"
    nodes["red"].content = "Làm công việc trong điều kiện bình thường"
    a = "Nghỉ hàng năm sau khi làm việc đủ 12 tháng trong điều kiện bình thường."
    assert choose(a, ["parent"], nodes) == "red"
    for s in [
        a + " Công việc nặng nhọc.",
        a + " Người lao động khuyết tật.",
        a.replace("đủ", "chưa đủ"),
        a.replace("12", "10"),
        a.replace("bình thường", "độc hại"),
    ]:
        assert choose(s, ["parent"], nodes) is None


def test_protect_top5_and_require_all_groups():
    pool = [str(i) for i in range(7)] + ["parent"]
    after = trial(pool, "parent", "child")
    assert after == pool[:6] + ["child", "parent"] and pool[-2] == "6"
    assert trial(pool, "0", "child") == pool[:7] + ["child"]
    assert coverage(after, [["0"], ["x", "child"]], 8)
    assert not coverage(after, [["0"], ["child"]], 5)
    assert not coverage(after, [], 8)


@pytest.mark.parametrize(
    "tail",
    [
        "ngày thường và cuối tuần",
        "ngày thường từ 22 giờ đến 23 giờ",
        "ngày thường lúc 23:30",
        "ngày thường, 02h sáng",
        "tính theo tiền lương của ngày làm việc bình thường",
        "bằng lương thực trả của công việc đang làm vào ngày thường",
        "ngày thường và chủ nhật",
        "ngày thường hoặc ngày nghỉ bù",
    ],
)
def test_ambiguous(tail):
    assert choose("Lương làm thêm " + tail, ["parent"], law()) is None


def test_referenced_shift():
    q = "Lương làm thêm theo khoản 3.9 bằng lương thực trả của công việc đang làm vào ngày thường."
    intro = "3.8. Chốt sổ ngày thường."
    shift = "3.9. Làm thêm từ 16 giờ đến 19 giờ trong ngày đó."
    assert choose(q, ["parent"], law(), [intro, shift]) == "red"
    for ps in [
        [intro],
        [shift],
        [intro, shift, shift],
        [intro, shift.replace("19", "23")],
        ["3.8. Chốt sổ ngày lễ.", shift],
        [intro, "3.9. Làm thêm khi cần."],
    ]:
        assert choose(q, ["parent"], law(), ps) is None


def test_unrelated_pending_task_is_not_negated_shift():
    q = "Thanh toán tiền làm thêm tại khoản 8.3 theo lương của ngày thường."
    shift = "8.3. Khi báo cáo chưa xong, làm thêm ngày thường."
    assert choose(q, ["parent"], law(), [shift]) == "red"
    assert choose(q, ["parent"], law(), ["8.3. Chưa làm thêm ngày thường."]) is None


def test_sibling_only_with_specific_cue_and_unprotected_tail():
    from point_probe import audit_pool

    nodes = law()
    for n in range(7):
        nodes[str(n)] = Row(**vars(nodes["parent"]))
        nodes[str(n)].clause = "other"
        nodes[str(n)].parent_path = ("D", "9", "other")
        nodes[str(n)].content = "Other"
    pool = [str(n) for n in range(7)] + ["red"]
    q = "Lương làm thêm ngày lễ."
    assert audit_pool(q, pool, nodes) == (pool[:7] + ["blue"], "blue")
    for text in ["Lương làm thêm ngày lễ và ngày thường.", "Lương làm thêm.", "Lương làm thêm ngày thường."]:
        assert audit_pool(text, pool, nodes) == (pool, None)
    rev = pool[::-1]
    assert audit_pool(q, rev, nodes) == (rev, None)
    nodes["red"].version = "old"
    assert audit_pool(q, pool, nodes) == (pool, None)
