"""50-Case Deep Legal Adversarial Stress Test for ACRA (2018-2026 Multi-Era + Full Labor Scope).

Tests 50 realistic, adversarial Vietnamese labor contract clauses across 7 domains & 6 time eras:
  1. Context routing (temporal filter + Venn scope activation)
  2. Corpus coverage (does the exact expected statutory article exist verbatim in provisions.jsonl?)
  3. Retrieval Top-8 accuracy (does ProtectedRetriever return an expected provision in top-8?)
  4. Draft template / evidence follow-up coverage

Run:
    . D:\\ACRA17\\Env.ps1
    $env:PYTHONPATH = "backend;.;$env:PYTHONPATH;D:\\ACRA17\\Work\\Tu_B_review\\main_refresh\\n2c\\packages"
    & $Py17 scripts/adversarial_legal_audit_50.py
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import Settings
from app.legal.context_router import build_contract_context, filter_corpus_venn
from app.legal.corpus_loader import load_corpus
from app.legal.data_graph import DataGraph, get_candidates
from app.legal.protected_retriever import ProtectedRetriever
from app.legal.topic_candidates import focus_topics
from app.risk.citation_validator import effective_provisions

CORPUS_DIR = ROOT / "data" / "legal_corpus_2018_2026"
MODEL_DIR = Path(
    os.environ.get(
        "ACRA_EMBEDDING_MODEL",
        r"D:\ACRA17\Work\Tu_B_review\admin_ce2e1ed\runtime\ait-dea33aa1ab339f38d66ae0a40e6c40e0a9249568",
    )
)


@dataclass(frozen=True)
class AdversarialCase:
    qid: str
    domain: str
    era_date: str
    title: str
    clause_text: str
    contract_hint: str
    expected_prefixes: tuple[str, ...]
    forbidden_doc_prefixes: tuple[str, ...] = ()


CASES: list[AdversarialCase] = [
    # --- 1. Contract Types, Formation, Probation & Multi-Era Transitions (10) ---
    AdversarialCase(
        "Q01", "Formation/Era", "2019-06-15",
        "HĐ mùa vụ dưới 12 tháng ký năm 2019 (BLLD 2012)",
        "Hai bên ký hợp đồng lao động theo mùa vụ hoặc theo một công việc nhất định có thời hạn dưới 12 tháng, sau đó gia hạn liên tiếp 3 lần.",
        "Hợp đồng lao động mùa vụ ký ngày 15/06/2019.",
        ("BLLD2012:art22",),
        ("BLLD2019:",),
    ),
    AdversarialCase(
        "Q02", "Formation/Era", "2026-03-01",
        "HĐ mùa vụ dưới 12 tháng ký năm 2026 (đã bị bãi bỏ)",
        "Hai bên giao kết hợp đồng lao động theo mùa vụ thời hạn 6 tháng; hết hạn sẽ tiếp tục gia hạn thêm 2 lần hợp đồng xác định thời hạn 12 tháng.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art20",),
        ("BLLD2012:",),
    ),
    AdversarialCase(
        "Q03", "Formation/Era", "2019-06-15",
        "Thử việc 90 ngày cho Giám đốc năm 2019 (BLLD 2012 chưa có 180 ngày)",
        "Thời gian thử việc đối với vị trí Giám đốc điều hành là 90 ngày, lương thử việc bằng 75% mức lương chính thức.",
        "Hợp đồng lao động ký ngày 15/06/2019.",
        ("BLLD2012:art27", "BLLD2012:art28"),
        ("BLLD2019:",),
    ),
    AdversarialCase(
        "Q04", "Formation/Era", "2026-03-01",
        "Thử việc 180 ngày cho người quản lý DN + 85% lương (2026)",
        "Thời gian thử việc đối với người quản lý doanh nghiệp là 180 ngày; tiền lương thử việc bằng 85% mức lương công việc và thử việc 2 lần cho cùng vị trí.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art25", "BLLD2019:art26"),
        ("BLLD2012:",),
    ),
    AdversarialCase(
        "Q05", "Formation/Era", "2026-08-01",
        "Hợp đồng lao động điện tử (BLLD 2019 Đ14 & NĐ 337/2025)",
        "Hợp đồng lao động điện tử này được giao kết thông qua phương tiện điện tử dưới hình thức thông điệp dữ liệu và nền tảng hợp đồng lao động điện tử có giá trị như văn bản.",
        "Hợp đồng lao động điện tử ký ngày 01/08/2026.",
        ("BLLD2019:art14", "ND337_2025:"),
    ),
    AdversarialCase(
        "Q06", "Formation/Era", "2026-03-01",
        "Hợp đồng lao động vô hiệu từng phần do sai thẩm quyền ký",
        "Hợp đồng lao động được ký bởi trưởng phòng không có ủy quyền hợp pháp; nếu một điều khoản trái luật thì toàn bộ hợp đồng tự động vô hiệu và người lao động không được hưởng lương.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art49", "BLLD2019:art50", "BLLD2019:art51"),
    ),
    AdversarialCase(
        "Q07", "Formation/Era", "2026-03-01",
        "Điều chuyển công việc khác vượt quá 60 ngày làm việc/năm",
        "Công ty có quyền điều chuyển người lao động sang làm công việc khác so với hợp đồng lao động trong thời hạn 90 ngày làm việc cộng dồn trong một năm mà không cần sự đồng ý và trả 70% lương cũ.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art29",),
    ),
    AdversarialCase(
        "Q08", "Formation/Era", "2026-03-01",
        "Cho thuê lại lao động vượt 12 tháng hoặc sai danh mục công việc",
        "Bên A cho thuê lại lao động sang làm việc tại công ty đối tác với thời hạn cho thuê lại lao động là 24 tháng liên tục và trả lương thấp hơn nhân viên cùng vị trí của bên thuê lại.",
        "Hợp đồng lao động cho thuê lại lao động ký ngày 01/03/2026.",
        ("BLLD2019:art52", "BLLD2019:art53", "BLLD2019:art54", "BLLD2019:art55", "BLLD2019:art56"),
    ),
    AdversarialCase(
        "Q09", "Formation/Era", "2026-03-01",
        "Hợp đồng đào tạo nghề & cam kết hoàn trả chi phí đào tạo",
        "Người lao động được đào tạo nghề nâng cao tay nghề phải cam kết làm việc 3 năm, nếu đơn phương chấm dứt trước hạn phải bồi hoàn gấp 3 lần chi phí đào tạo và nộp thêm phí học nghề.",
        "Hợp đồng lao động kèm cam kết đào tạo nghề ký ngày 01/03/2026.",
        ("BLLD2019:art61", "BLLD2019:art62"),
    ),
    AdversarialCase(
        "Q10", "Formation/Era", "2026-03-01",
        "Tạm hoãn thực hiện hợp đồng lao động (nghĩa vụ quân sự / mang thai)",
        "Khi người lao động thực hiện nghĩa vụ quân sự hoặc tạm hoãn hợp đồng lao động, công ty không có nghĩa vụ nhận lại người lao động sau khi hết thời hạn tạm hoãn.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art30", "BLLD2019:art31"),
    ),

    # --- 2. Wages, Min-Wage Multi-Era, Deductions & Allowances (9) ---
    AdversarialCase(
        "Q11", "Wages/Era", "2018-06-01",
        "Lương tối thiểu vùng I năm 2018 (NĐ 141/2017 = 3.980.000đ)",
        "Mức lương cơ bản của người lao động làm việc tại Quận 1, TP.HCM (Vùng I) là 3.500.000 đồng/tháng.",
        "Hợp đồng lao động ký ngày 01/06/2018 tại Quận 1, TP.HCM.",
        ("ND141_2017:art3:cl1", "BLLD2012:art90", "BLLD2012:art91"),
        ("ND293_2025:", "ND74_2024:", "ND38_2022:"),
    ),
    AdversarialCase(
        "Q12", "Wages/Era", "2020-05-01",
        "Lương tối thiểu vùng I năm 2020 (NĐ 90/2019 = 4.420.000đ)",
        "Mức lương chính hàng tháng tại Hà Nội (Vùng I) là 4.200.000 đồng/tháng cho nhân viên toàn thời gian.",
        "Hợp đồng lao động ký ngày 01/05/2020 tại Hà Nội.",
        ("ND90_2019:art3:cl1", "BLLD2012:art90", "BLLD2012:art91"),
        ("ND293_2025:", "ND141_2017:"),
    ),
    AdversarialCase(
        "Q13", "Wages/Era", "2022-08-01",
        "Lương tối thiểu vùng I sau 01/07/2022 (NĐ 38/2022 = 4.680.000đ)",
        "Mức lương tối thiểu tháng trả cho người lao động tại Quận Cầu Giấy, Hà Nội (Vùng I) là 4.500.000 đồng/tháng.",
        "Hợp đồng lao động ký ngày 01/08/2022 tại Hà Nội.",
        ("ND38_2022:art3:cl1", "BLLD2019:art90", "BLLD2019:art91"),
        ("ND293_2025:", "ND90_2019:"),
    ),
    AdversarialCase(
        "Q14", "Wages/Era", "2025-03-01",
        "Lương tối thiểu vùng I năm 2025 (NĐ 74/2024 = 4.960.000đ)",
        "Tiền lương cơ bản theo tháng trả cho người lao động tại TP.HCM (Vùng I) là 4.800.000 đồng/tháng.",
        "Hợp đồng lao động ký ngày 01/03/2025 tại TP.HCM.",
        ("ND74_2024:art3:cl1", "BLLD2019:art90", "BLLD2019:art91"),
        ("ND293_2025:", "ND38_2022:"),
    ),
    AdversarialCase(
        "Q15", "Wages/Era", "2026-03-01",
        "Lương tối thiểu vùng I tháng & giờ năm 2026 (NĐ 293/2025 = 5.310.000đ / 25.500đ)",
        "Mức lương cơ bản tháng của nhân viên tại Quận 1, TP.HCM (Vùng I) là 5.000.000 đồng/tháng, lương theo giờ là 23.000 đồng/giờ.",
        "Hợp đồng lao động ký ngày 01/03/2026 tại TP.HCM.",
        ("ND293_2025:art3", "BLLD2019:art90", "BLLD2019:art91"),
        ("ND74_2024:", "ND38_2022:"),
    ),
    AdversarialCase(
        "Q16", "Wages/Era", "2026-03-01",
        "Trả lương chậm quá 15 ngày không trả lãi",
        "Trường hợp công ty gặp khó khăn dòng tiền được phép trả lương chậm tối đa 45 ngày mà không phải đền bù thêm tiền lãi chậm trả lương.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art97",),
    ),
    AdversarialCase(
        "Q17", "Wages/Era", "2026-03-01",
        "Trả lương bằng USD cho NLĐ Việt Nam",
        "Tiền lương hàng tháng của người lao động Việt Nam cư trú tại Việt Nam được thanh toán bằng ngoại tệ USD chuyển khoản.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art95",),
    ),
    AdversarialCase(
        "Q18", "Wages/Era", "2026-03-01",
        "Phạt tiền cắt lương, khấu trừ 40% lương hàng tháng",
        "Nếu người lao động đi muộn hoặc làm sai quy trình sẽ bị phạt tiền trừ trực tiếp 40% tiền lương thực trả hàng tháng.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art102", "BLLD2019:art127"),
    ),
    AdversarialCase(
        "Q19", "Wages/Era", "2026-03-01",
        "Tiền lương ngừng việc do sự cố điện nước hoặc dịch bệnh",
        "Trong trường hợp phải ngừng việc do sự cố về điện, nước hoặc thiên tai dịch bệnh không do lỗi của người lao động, công ty không trả lương ngừng việc.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art99",),
    ),

    # --- 3. Working Time, OT, Night Work, Leave & Holidays (6) ---
    AdversarialCase(
        "Q20", "Time/Leave", "2026-03-01",
        "Làm thêm giờ vượt trần 40 giờ/tháng hoặc 200 giờ/năm",
        "Người lao động có nghĩa vụ làm thêm giờ theo yêu cầu công ty lên tới 60 giờ/tháng và 350 giờ/năm không cần sự đồng ý trước.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art107", "ND145_2020:art60"),
    ),
    AdversarialCase(
        "Q21", "Time/Leave", "2026-03-01",
        "Làm thêm giờ ban đêm vào ngày lễ Tết trả 200%",
        "Tiền lương làm thêm giờ vào ban đêm và làm thêm vào ngày nghỉ lễ, tết được tính thống nhất bằng 200% đơn giá tiền lương ngày thường.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art98", "ND145_2020:art55", "ND145_2020:art57"),
    ),
    AdversarialCase(
        "Q22", "Time/Leave", "2026-03-01",
        "Nghỉ phép năm 12 ngày, thâm niên 5 năm +1 ngày, thanh toán khi thôi việc",
        "Người lao động chỉ được nghỉ phép hằng năm 6 ngày/năm; ngày phép năm chưa nghỉ hết khi thôi việc sẽ tự động hủy bỏ, không thanh toán bằng tiền.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art113", "BLLD2019:art114"),
    ),
    AdversarialCase(
        "Q23", "Time/Leave", "2026-03-01",
        "Nghỉ việc riêng hưởng nguyên lương (kết hôn, tang chế)",
        "Người lao động xin nghỉ việc riêng khi bản thân kết hôn hoặc cha mẹ đẻ mất phải trừ vào phép năm hoặc nghỉ không hưởng lương.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art115",),
    ),
    AdversarialCase(
        "Q24", "Time/Leave", "2026-03-01",
        "Nghỉ lễ Tết 11 ngày & thêm 2 ngày lễ cho NLĐ nước ngoài",
        "Người lao động nước ngoài làm việc tại Việt Nam chỉ được nghỉ các ngày lễ, tết chung của Việt Nam và không được nghỉ thêm ngày Tết cổ truyền hay Quốc khánh của nước mình.",
        "Hợp đồng lao động với người lao động nước ngoài ký ngày 01/03/2026.",
        ("BLLD2019:art112",),
    ),
    AdversarialCase(
        "Q25", "Time/Leave", "2019-06-15",
        "Trần làm thêm giờ năm 2019 là 30 giờ/tháng (BLLD 2012 Đ106)",
        "Người lao động cam kết làm thêm giờ tối đa 40 giờ trong 01 tháng và 250 giờ trong 01 năm.",
        "Hợp đồng lao động ký ngày 15/06/2019.",
        ("BLLD2012:art106",),
        ("BLLD2019:",),
    ),

    # --- 4. Termination, Notice, Severance & Special Industries (7) ---
    AdversarialCase(
        "Q26", "Termination", "2026-03-01",
        "Báo trước khi đơn phương chấm dứt: 45 ngày thường vs 120 ngày ngành đặc thù",
        "Khi muốn đơn phương chấm dứt hợp đồng lao động không xác định thời hạn, nhân viên văn phòng phải báo trước ít nhất 90 ngày, riêng quản lý doanh nghiệp hoặc thành viên tổ lái tàu bay báo trước 120 ngày.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art35", "ND145_2020:art7"),
    ),
    AdversarialCase(
        "Q27", "Termination", "2026-03-01",
        "NSDLĐ đơn phương chấm dứt khi NLĐ bỏ việc 5 ngày hoặc ốm 12 tháng",
        "Công ty có quyền đơn phương chấm dứt hợp đồng ngay lập tức mà không cần báo trước nếu người lao động tự ý nghỉ việc 2 ngày không lý do hoặc không hoàn thành công việc theo đánh giá cảm tính.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art36",),
    ),
    AdversarialCase(
        "Q28", "Termination", "2026-03-01",
        "Cấm NSDLĐ đơn phương chấm dứt khi đang nghỉ ốm đau, phép năm, thai sản",
        "Công ty được quyền đơn phương chấm dứt hợp đồng lao động trong thời gian người lao động đang nghỉ ốm đau, nghỉ hằng năm hoặc đang nuôi con dưới 12 tháng tuổi.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art37",),
    ),
    AdversarialCase(
        "Q29", "Termination", "2026-03-01",
        "Thay đổi cơ cấu, công nghệ, lý do kinh tế & trợ cấp mất việc làm",
        "Khi doanh nghiệp tái cơ cấu, thay đổi công nghệ hoặc vì lý do kinh tế phải cho thôi việc nhiều lao động, công ty không cần lập phương án sử dụng lao động và không trả trợ cấp mất việc làm.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art42", "BLLD2019:art44", "BLLD2019:art47"),
    ),
    AdversarialCase(
        "Q30", "Termination", "2026-03-01",
        "Trợ cấp thôi việc & thời hạn thanh toán 14 ngày làm việc khi chấm dứt",
        "Khi chấm dứt hợp đồng lao động, công ty thanh toán các khoản quyền lợi và trả sổ bảo hiểm xã hội trong thời hạn 60 ngày và không chi trả trợ cấp thôi việc cho thời gian không đóng bảo hiểm thất nghiệp.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art46", "BLLD2019:art48"),
    ),
    AdversarialCase(
        "Q31", "Termination", "2026-03-01",
        "Nghĩa vụ khi đơn phương chấm dứt hợp đồng trái pháp luật",
        "Nếu công ty đơn phương chấm dứt hợp đồng lao động trái pháp luật thì chỉ phải trả 1 tháng lương và không phải nhận người lao động trở lại làm việc.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art41", "BLLD2019:art40"),
    ),
    AdversarialCase(
        "Q32", "Termination", "2019-06-15",
        "NLĐ đơn phương chấm dứt HĐ xác định thời hạn năm 2019 (BLLD 2012 Đ37)",
        "Người lao động làm hợp đồng xác định thời hạn 24 tháng không được đơn phương chấm dứt hợp đồng trừ trường hợp công ty đồng ý bằng văn bản.",
        "Hợp đồng lao động ký ngày 15/06/2019.",
        ("BLLD2012:art37",),
        ("BLLD2019:",),
    ),

    # --- 5. Discipline, Work Rules, Damages, NDA & Disputes (5) ---
    AdversarialCase(
        "Q33", "Discipline/Dispute", "2026-03-01",
        "Sa thải trái căn cứ Điều 125 & thời hiệu xử lý kỷ luật 6 tháng",
        "Công ty có quyền áp dụng hình thức kỷ luật sa thải ngay đối với hành vi đi làm muộn 3 lần và áp dụng thời hiệu xử lý kỷ luật lao động lên đến 24 tháng.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art125", "BLLD2019:art123", "BLLD2019:art122"),
    ),
    AdversarialCase(
        "Q34", "Discipline/Dispute", "2026-03-01",
        "Nội quy lao động bằng văn bản & đăng ký nội quy (DN >= 10 NLĐ)",
        "Công ty sử dụng 50 lao động áp dụng nội quy lao động ban hành nội bộ chưa đăng ký với cơ quan chuyên môn về lao động để xử lý kỷ luật.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art118", "BLLD2019:art119"),
    ),
    AdversarialCase(
        "Q35", "Discipline/Dispute", "2026-03-01",
        "Bồi thường thiệt hại dụng cụ thiết bị tối đa 3 tháng lương",
        "Nếu người lao động do sơ suất làm hư hỏng máy tính công ty trị giá 15 triệu đồng thì phải bồi thường 100% giá trị mua mới và bị trừ toàn bộ lương tháng đó.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art129", "BLLD2019:art102"),
    ),
    AdversarialCase(
        "Q36", "Discipline/Dispute", "2026-03-01",
        "Bảo mật bí mật kinh doanh, công nghệ & cấm cạnh tranh (NDA/NCA)",
        "Người lao động phải bảo vệ bí mật kinh doanh, bí mật công nghệ và không được làm việc cho bất kỳ đối thủ cạnh tranh nào trong vòng 5 năm sau khi nghỉ việc, vi phạm phạt 1 tỷ đồng.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art21:cl2", "TT10_2020:art4"),
    ),
    AdversarialCase(
        "Q37", "Discipline/Dispute", "2026-03-01",
        "Giải quyết tranh chấp lao động cá nhân & thời hiệu yêu cầu 6 tháng/1 năm",
        "Mọi tranh chấp lao động cá nhân kể cả tranh chấp về xử lý kỷ luật sa thải hoặc đơn phương chấm dứt hợp đồng không được khởi kiện ra Tòa án; thời hiệu yêu cầu giải quyết tranh chấp là 30 ngày.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BLLD2019:art188", "BLLD2019:art190"),
    ),

    # --- 6. Special Worker Groups (7) ---
    AdversarialCase(
        "Q38", "SpecialWorker", "2026-03-01",
        "Lao động nữ mang thai & nghỉ thai sản 6 tháng, đi làm sớm sau 4 tháng",
        "Lao động nữ mang thai từ tháng thứ 7 vẫn phải làm việc ban đêm và làm thêm giờ; thời gian nghỉ thai sản chỉ tối đa 4 tháng và không được nghỉ 60 phút mỗi ngày khi nuôi con dưới 12 tháng tuổi.",
        "Hợp đồng lao động với lao động nữ mang thai ký ngày 01/03/2026.",
        ("BLLD2019:art137", "BLLD2019:art139", "BHXH2024:art53"),
    ),
    AdversarialCase(
        "Q39", "SpecialWorker", "2026-03-01",
        "Lao động nam đóng BHXH nghỉ chế độ thai sản khi vợ sinh con",
        "Lao động nam đang đóng bảo hiểm xã hội bắt buộc khi vợ sinh con không được nghỉ hưởng chế độ thai sản theo Luật Bảo hiểm xã hội.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BHXH2024:art53", "BHXH2024:art50"),
    ),
    AdversarialCase(
        "Q40", "SpecialWorker", "2026-03-01",
        "Lao động chưa thành niên (15-18 tuổi) giờ làm 8h/ngày, 40h/tuần",
        "Người lao động 16 tuổi chưa thành niên phải làm việc 10 giờ/ngày, 54 giờ/tuần và làm ca đêm tại phân xưởng hóa chất.",
        "Hợp đồng lao động với người lao động chưa thành niên 16 tuổi ký ngày 01/03/2026.",
        ("BLLD2019:art146", "BLLD2019:art147", "TT09_2020:"),
    ),
    AdversarialCase(
        "Q41", "SpecialWorker", "2026-03-01",
        "Người lao động cao tuổi (đủ tuổi nghỉ hưu) ký nhiều lần HĐ xác định thời hạn",
        "Người lao động cao tuổi đã đủ tuổi nghỉ hưu phải ký hợp đồng lao động không xác định thời hạn sau lần thứ 2 và không được thỏa thuận rút ngắn thời giờ làm việc hằng ngày.",
        "Hợp đồng lao động với người lao động cao tuổi ký ngày 01/03/2026.",
        ("BLLD2019:art148", "BLLD2019:art149", "ND135_2020:"),
    ),
    AdversarialCase(
        "Q42", "SpecialWorker", "2026-03-01",
        "Người lao động khuyết tật suy giảm >= 51% cấm ép làm thêm/ban đêm",
        "Người lao động là người khuyết tật bị suy giảm khả năng lao động 61% bắt buộc phải làm thêm giờ và làm việc vào ban đêm theo lịch phân ca của công ty.",
        "Hợp đồng lao động với người khuyết tật ký ngày 01/03/2026.",
        ("BLLD2019:art159", "BLLD2019:art160"),
    ),
    AdversarialCase(
        "Q43", "SpecialWorker", "2026-03-01",
        "Người giúp việc gia đình: báo trước 15 ngày & trả BHXH/BHYT vào lương",
        "Người giúp việc gia đình khi muốn đơn phương chấm dứt hợp đồng lao động phải báo trước 45 ngày và chủ nhà không phải chi trả thêm khoản tiền tương đương mức đóng bảo hiểm xã hội, bảo hiểm y tế.",
        "Hợp đồng lao động giúp việc gia đình ký ngày 01/03/2026.",
        ("BLLD2019:art162", "BLLD2019:art163"),
    ),
    AdversarialCase(
        "Q44", "SpecialWorker", "2026-08-01",
        "Lao động nước ngoài tại VN: GPLĐ (NĐ 219/2025), BHXH, Thuế TNCN 20%",
        "Chuyên gia người nước ngoài làm việc tại Việt Nam thời hạn 24 tháng không cần giấy phép lao động, công ty không đóng bảo hiểm xã hội bắt buộc và không khấu trừ thuế thu nhập cá nhân.",
        "Hợp đồng lao động với người lao động nước ngoài ký ngày 01/08/2026.",
        ("BLLD2019:art151", "ND219_2025:", "TTNCN2025:", "BHXH2024:art2"),
    ),

    # --- 7. Social Insurance, BHTN, OSH, Trade Union & Personal Data (6) ---
    AdversarialCase(
        "Q45", "Social/OSH/Data", "2026-03-01",
        "Chế độ ốm đau BHXH 2024 (tối đa 30-60 ngày/năm, hưởng 75%)",
        "Người lao động nghỉ ốm đau có giấy xác nhận của cơ sở khám chữa bệnh nhưng công ty không làm hồ sơ giải quyết chế độ ốm đau theo Luật Bảo hiểm xã hội 2024.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BHXH2024:art42", "BHXH2024:art43", "BHXH2024:art45"),
    ),
    AdversarialCase(
        "Q46", "Social/OSH/Data", "2026-03-01",
        "Điều kiện hưởng lương hưu (đủ 15 năm BHXH) & BHXH một lần theo BHXH 2024",
        "Người lao động tham gia bảo hiểm xã hội bắt buộc phải đóng đủ tối thiểu 20 năm mới được hưởng lương hưu và không có quyền hưởng bảo hiểm xã hội một lần theo Luật Bảo hiểm xã hội 2024.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BHXH2024:art64", "BHXH2024:art66", "BHXH2024:art70"),
    ),
    AdversarialCase(
        "Q47", "Social/OSH/Data", "2026-03-01",
        "Bảo hiểm thất nghiệp & trợ cấp thất nghiệp (Luật Việc làm 2025 & NĐ 374/2025)",
        "Công ty không đóng bảo hiểm thất nghiệp cho hợp đồng lao động xác định thời hạn 12 tháng và từ chối xác nhận thời gian đóng bảo hiểm thất nghiệp để người lao động hưởng trợ cấp thất nghiệp.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("VL2025:", "ND374_2025:"),
    ),
    AdversarialCase(
        "Q48", "Social/OSH/Data", "2026-03-01",
        "An toàn vệ sinh lao động: khám sức khỏe, PPE, huấn luyện & tai nạn LĐ",
        "Người lao động làm việc trong môi trường độc hại phải tự mua phương tiện bảo vệ cá nhân, không được khám sức khỏe định kỳ hằng năm, không được huấn luyện an toàn vệ sinh lao động và công ty không chịu trách nhiệm khi xảy ra tai nạn lao động.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("ATVSLD2015:art14", "ATVSLD2015:art21", "ATVSLD2015:art23", "ATVSLD2015:art38", "ATVSLD2015:art39"),
    ),
    AdversarialCase(
        "Q49", "Social/OSH/Data", "2026-03-01",
        "Quyền gia nhập Công đoàn & kinh phí công đoàn 2% (Luật Công đoàn 2024)",
        "Người lao động cam kết không thành lập, không gia nhập tổ chức công đoàn và công ty trừ trực tiếp 2% kinh phí công đoàn vào tiền lương hàng tháng của người lao động.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("CD2024:", "BLLD2019:art170"),
    ),
    AdversarialCase(
        "Q50", "Social/OSH/Data", "2026-03-01",
        "Bảo vệ dữ liệu cá nhân trong tuyển dụng & quản lý NLĐ (Luật BVDLCN 2025)",
        "Công ty được toàn quyền lưu trữ vĩnh viễn hồ sơ dữ liệu cá nhân của ứng viên không trúng tuyển, theo dõi thiết bị cá nhân và chia sẻ dữ liệu người lao động cho bên thứ ba mà không cần sự đồng ý.",
        "Hợp đồng lao động ký ngày 01/03/2026.",
        ("BVDLCN2025:art25", "ND356_2025:"),
        ("ND13_2023:",),
    ),
]


def main() -> int:
    corpus = load_corpus(CORPUS_DIR, allow_draft=True)
    graph = DataGraph(corpus, allow_draft=True)
    cfg = Settings(
        APP_ENV="dev",
        DEV_LLM_PROVIDER="gemini",
        GRAPH_MIN_BASELINE_BACKUPS=2,
        DATA_GRAPH_ENABLED=True,
        EMBEDDING_DEVICE="cpu",
        EMBEDDING_CACHE_PATH=str(CORPUS_DIR / "legal.sqlite3"),
        EMBEDDING_MODEL_DIR=str(MODEL_DIR),
    )
    retriever = ProtectedRetriever(corpus, cfg, ROOT)
    assert retriever.error is None, f"ProtectedRetriever init failed: {retriever.error}"

    all_cids = [p.citation_id for p in corpus.provisions]

    in_corpus = 0
    in_pool = 0
    hit_top8 = 0
    zero_leak = 0
    failures: list[tuple[str, str, str, list[str], list[str]]] = []

    for c in CASES:
        day = date.fromisoformat(c.era_date)
        full_text = f"{c.contract_hint}\n{c.clause_text}"
        ctx = build_contract_context(full_text, fallback_date=day, override_date=day)
        venn_provs = filter_corpus_venn(corpus, ctx)
        allowed = frozenset(p.document_id for p in venn_provs)

        # 1) Check if expected prefix exists anywhere in corpus
        has_corpus = any(
            any(cid.startswith(pref) for cid in all_cids)
            for pref in c.expected_prefixes
        )
        if has_corpus:
            in_corpus += 1

        # 2) Check if expected prefix is active in routed pool on day
        effective = {
            cid: p for cid, p in effective_provisions(corpus, day).items()
            if p.document_id in allowed
        }
        pool_cids = list(effective.keys())
        has_pool = any(
            any(cid.startswith(pref) for cid in pool_cids)
            for pref in c.expected_prefixes
        )
        if has_pool:
            in_pool += 1

        # 3) Run full ProtectedRetriever + DataGraph + focus_topics (exact production path)
        rankers, emb_fb = retriever.prepare([c.clause_text], day, allowed_doc_ids=allowed)
        assert not emb_fb, f"Embedding fallback on {c.qid}: {emb_fb}"
        candidates, _fallback = get_candidates(
            rankers[0], graph, c.clause_text, ["OTHER"], day, cfg, allowed_doc_ids=allowed
        )
        pool = list(candidates)
        pool = focus_topics(pool, c.clause_text, effective)
        top8 = [item.citation_id for item in pool[:8]]

        matched = [cid for cid in top8 if any(cid.startswith(p) for p in c.expected_prefixes)]
        leaked = [cid for cid in top8 if any(cid.startswith(p) for p in c.forbidden_doc_prefixes)]

        if matched:
            hit_top8 += 1
        if not leaked:
            zero_leak += 1

        if not (has_corpus and has_pool and matched and not leaked):
            reason = []
            if not has_corpus:
                reason.append("MISSING_IN_CORPUS")
            elif not has_pool:
                reason.append("FILTERED_OUT_BY_ROUTER")
            if not matched:
                reason.append("MISSED_TOP8")
            if leaked:
                reason.append(f"ERA_LEAK({leaked})")
            failures.append((c.qid, c.title, "+".join(reason), list(c.expected_prefixes), top8[:5]))

    print("=" * 88)
    print(f"50-CASE DEEP LEGAL ADVERSARIAL AUDIT — {CORPUS_DIR.name}")
    print("=" * 88)
    print(f"  1. In-Corpus Verbatim Coverage : {in_corpus:2d} / {len(CASES)}")
    print(f"  2. Active in Routed Venn Pool  : {in_pool:2d} / {len(CASES)}")
    print(f"  3. Retrieval Hit@8             : {hit_top8:2d} / {len(CASES)}")
    print(f"  4. Zero Cross-Era Leakage      : {zero_leak:2d} / {len(CASES)}")
    print("=" * 88)

    if failures:
        print(f"\nFAILURES / GAPS FOUND ({len(failures)}):")
        for qid, title, reason, exp, got in failures:
            print(f"  [{qid}] {reason:30s} | {title}")
            print(f"        expected: {exp}")
            print(f"        got top5: {got}")
    else:
        print("\nALL 50 / 50 ADVERSARIAL CASES PASSED WITH ZERO LEAKAGE!")

    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
