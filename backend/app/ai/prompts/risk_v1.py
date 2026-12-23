"""Prompt Risk Analysis (LLM #2) — SINH từ taxonomy, version pin (TDD §15, Phụ lục C.2, C-15 khung).

Hợp đồng gửi đi (`risk_analysis_request_v2`, TDD §15.1): role, risk_taxonomy (nhãn + định nghĩa),
basis_types, candidates (catalog dedupe theo ID), items[{clause_id, masked_text, clause_labels,
candidate_ids, related_clauses}]. KHÔNG có canonical/original, start/end, structure (INV-04).
Phản hồi model phải trả: `risk_output_v2` (TDD §15.2). Model KHÔNG trả severity, role, span, quote,
model_id, prompt_version, các version pin — backend đóng dấu (INV-05, INV-06).

Nhãn lấy từ `app.risk.taxonomy.RISK_LABELS` (nguồn duy nhất, DEC-20). Câu định nghĩa nhãn đặt ở đây vì
`taxonomy.py` chỉ giữ nhãn + bảng severity; `tests/unit/test_risk_prompt.py` buộc khóa của
RISK_LABEL_DEFINITIONS == RISK_LABELS (đúng thứ tự) nên thêm/xóa nhãn mà quên định nghĩa là test đỏ.
Định nghĩa chép từ cột "Gom từ" của docs/RISK_TAXONOMY_v0.1.md, không chứa số Điều/tên luật.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping

from app.core.enums import BasisType
from app.risk.taxonomy import (
    MAX_RISK_LABELS_PER_CLAUSE,
    RISK_LABELS,
    RISK_TAXONOMY_VERSION,
)

# v2 (X-22, W5): định nghĩa căn cứ theo vai trò (BRD 3.2, N1–N3 / E1–E3), phân tích như thể có hiệu lực,
# quy tắc cận chắc chắn, LV nghi ngờ không có căn cứ ⇒ INSUFFICIENT, cách nhắc luật, related_clause_ids (FR-32),
# context chung (FR-33). Số đo của v1 không so trực tiếp với v2.
RISK_PROMPT_VERSION = "risk_prompt_v2"
REQUEST_SCHEMA_VERSION = "risk_analysis_request_v2"
OUTPUT_SCHEMA_VERSION = "risk_output_v2"

RISK_LABEL_DEFINITIONS: dict[str, str] = {
    "CONTRACT_TERM_TYPE": "Loại và thời hạn hợp đồng: quá 36 tháng, ký nối tiếp quá số lần cho phép, tự động hết hạn hoặc gia hạn.",
    "PROBATION": "Thời hạn, tiền lương trong thời gian thử việc, phạt khi hủy thử việc. Mức lương công việc làm mốc so sánh không phải lỗi thứ hai.",
    "WAGE_AMOUNT_COMPONENTS": "Mức lương và cấu phần: lương dưới mức tối thiểu vùng, gộp phụ cấp vào lương, tiền làm thêm giờ thấp hơn luật, mơ hồ lương gross hay net và thuế.",
    "BONUS_BENEFITS": "Thưởng, phụ cấp, phúc lợi. Xét tiêu chí hưởng mơ hồ, quyền quyết định tùy ý hoặc cam kết chi cố định dài hạn.",
    "PAYMENT_TIMING_METHOD": "Kỳ hạn và phương thức trả lương; lương phụ thuộc điều kiện.",
    "WORKING_HOURS_OVERTIME": "Giờ làm việc thường, làm thêm giờ bắt buộc, vượt trần giờ làm thêm.",
    "REST_AND_LEAVE": "Nghỉ giữa ca, nghỉ hằng tuần, phép năm, nghỉ lễ, nghỉ việc riêng, thanh toán ngày phép chưa nghỉ.",
    "SOCIAL_INSURANCE": "Bảo hiểm xã hội, y tế, thất nghiệp: không đóng hoặc đóng thấp, đẩy phần của công ty sang người lao động.",
    "OSH_OBLIGATION": "An toàn vệ sinh lao động: đẩy chi phí bảo hộ, khám sức khỏe, tai nạn lao động sang người lao động.",
    "UNILATERAL_CHANGE": "Đơn phương đổi lương, công việc, địa điểm, ca làm; sửa hợp đồng; mô tả công việc để mở.",
    "PENALTY_DEDUCTION_DAMAGES": "Phạt tiền, khấu trừ lương, bồi thường vượt luật, phạt khi nghỉ việc.",
    "DISCIPLINE_OBLIGATION": "Hình thức, căn cứ, thủ tục kỷ luật và nghĩa vụ áp đặt. Phạt tiền hoặc cắt lương riêng lẻ thuộc nhóm phạt và khấu trừ.",
    "POST_EMPLOYMENT_RESTRICTION": "Bảo mật, không cạnh tranh, chuyển giao sở hữu trí tuệ, hạn chế sau khi nghỉ việc.",
    "DEPOSIT_DOCUMENT_HELD": "Đặt cọc, ký quỹ, giữ bản chính giấy tờ của người lao động.",
    "DISCRIMINATION_PROTECTED_GROUPS": "Phân biệt đối xử; cấm kết hôn hoặc mang thai; đối xử bất lợi với nhóm được bảo vệ.",
    "TRAINING_COMMITMENT": "Đào tạo: hoàn trả chi phí, thời gian cam kết, lợi dụng đào tạo để ràng buộc.",
    "TERMINATION_GROUNDS_NOTICE": "Căn cứ chấm dứt hợp đồng của mỗi bên, thời hạn báo trước, điều kiện để người lao động nghỉ.",
    "TERMINATION_SETTLEMENT": "Trợ cấp thôi việc và mất việc, thanh toán cuối cùng, trả giấy tờ, bàn giao.",
    "WAIVER_RIGHTS_DISPUTE": "Buộc người lao động từ bỏ quyền khiếu nại, khởi kiện; cấm hoặc hạn chế tham gia công đoàn; loại trừ thẩm quyền giải quyết tranh chấp.",
    "PERSONAL_DATA_PRIVACY": "Thu thập, chia sẻ, giám sát dữ liệu cá nhân của người lao động.",
    "CONTRACT_FORM_RULES": "Hình thức hợp đồng, quyền nhận và giữ bản hợp đồng của mỗi bên, nội quy kèm theo, quyền giải thích của công ty.",
}

# Thứ tự ưu tiên khi thỏa nhiều loại: LV, rồi UF, rồi AM (docs/RISK_TAXONOMY_v0.1.md, "Giới hạn đã biết").
BASIS_TYPE_DEFINITIONS: dict[str, str] = {
    BasisType.LEGAL_VIOLATION.value: (
        "Xung đột quy định cấm hoặc bắt buộc, hoặc vượt ngưỡng pháp luật rõ ràng trong căn cứ được cung cấp. "
        "Điều khoản hạ quyền lợi của người lao động xuống dưới mức pháp luật bảo vệ thuộc loại này, không thuộc UNFAVORABLE."
    ),
    BasisType.UNFAVORABLE.value: (
        "Hợp pháp, không thấp hơn mức sàn, nhưng bất lợi đáng kể cho vai trò đang phân tích. Với EMPLOYEE: "
        "(N1) giá trị định lượng nằm đúng tại cận pháp luật bất lợi cho người lao động; (N2) người sử dụng lao động "
        "được quyền đơn phương hoặc quyết định rộng mà không có điều kiện, giới hạn, báo trước hay bù đắp; (N3) chuyển "
        "chi phí hoặc rủi ro sang người lao động trong biên pháp luật cho phép nhưng phạm vi rộng. Với EMPLOYER: (E1) "
        "mất hoặc bị hạn chế quyền pháp luật cho, hoặc mất bảo vệ về quy trình; (E2) trách nhiệm không có mức trần hoặc "
        "một chiều; (E3) cam kết tài chính hoặc phúc lợi cố định, dài hạn, không điều kiện, không cơ chế điều chỉnh. "
        "Trả cao hơn mức tối thiểu trong thời hạn ngắn không phải rủi ro."
    ),
    BasisType.AMBIGUOUS.value: (
        "Thiếu số liệu hoặc điều kiện đáng lẽ phải có, câu chữ có thể hiểu nhiều cách, hoặc hai điều khoản trong cùng "
        "hợp đồng nói khác nhau."
    ),
}

# Schema cho provider structured output = phần model-facing của risk_output_v2 (enum sinh từ code).
# Ràng buộc chéo (SUPPORTED ⇒ citation không rỗng, v.v.) KHÔNG đưa vào đây vì provider không hỗ trợ
# allOf/if-then; adapter kiểm trong `validate_batch_response`.
RESPONSE_SCHEMA: dict = {
    "type": "object",
    "required": ["schema_version", "items"],
    "additionalProperties": False,
    "properties": {
        "schema_version": {"type": "string", "enum": [OUTPUT_SCHEMA_VERSION]},
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "required": [
                    "clause_id",
                    "basis_type",
                    "risk_labels",
                    "citation_ids",
                    "evidence_status",
                    "explanation",
                ],
                "additionalProperties": False,
                "properties": {
                    "clause_id": {"type": "string"},
                    "basis_type": {"type": "string", "enum": list(BASIS_TYPE_DEFINITIONS)},
                    "risk_labels": {
                        "type": "array",
                        "minItems": 1,
                        "maxItems": MAX_RISK_LABELS_PER_CLAUSE,
                        "uniqueItems": True,
                        "items": {"type": "string", "enum": list(RISK_LABELS)},
                    },
                    "citation_ids": {"type": "array", "uniqueItems": True, "items": {"type": "string"}},
                    "evidence_status": {"type": "string", "enum": ["SUPPORTED", "INSUFFICIENT_EVIDENCE"]},
                    "explanation": {"type": "string"},
                    # related_clause_ids: khóa tùy chọn (X-16). Schema provider KHÔNG ràng buộc mẫu cl_NNNN;
                    # risk_adapter kiểm mẫu cl_NNNN, thuộc related_clauses của chính clause, không trùng.
                    "related_clause_ids": {"type": "array", "uniqueItems": True, "items": {"type": "string"}},
                },
            },
        },
    },
}


def build_system_prompt() -> str:
    """Không chứa role, nhãn hay định nghĩa (các phần đó nằm trong request theo TDD §15.1)."""
    return (
        "Bạn phát hiện rủi ro trong từng điều khoản của hợp đồng lao động Việt Nam, theo góc nhìn của vai trò "
        "trong trường `role` (EMPLOYEE = người lao động, EMPLOYER = người sử dụng lao động).\n"
        "Văn bản đã che thông tin cá nhân bằng placeholder (ví dụ <NAME>___, <PHONE>__): coi là giá trị đã ẩn, "
        "không suy đoán, không nhắc lại placeholder.\n\n"
        "Đầu vào là JSON `risk_analysis_request_v2`. Nhãn rủi ro và định nghĩa nằm ở `risk_taxonomy`; loại căn "
        "cứ nằm ở `basis_types`. Chỉ được dùng đúng các nhãn và loại đó.\n"
        "Chọn MỘT basis_type cho cả điều khoản. Nếu điều khoản thỏa nhiều loại, ưu tiên LEGAL_VIOLATION, rồi "
        "UNFAVORABLE, rồi AMBIGUOUS. Phân tích như thể điều khoản đã có hiệu lực (hợp đồng đã ký) để thấy tác hại. "
        "Điều khoản có lợi hơn mức pháp luật yêu cầu cho vai trò đang phân tích không phải rủi ro của vai trò đó.\n\n"
        "Duyệt lần lượt TẤT CẢ items. Đánh giá dấu hiệu rủi ro trước, kiểm chứng nguồn sau. "
        "Thiếu căn cứ không đồng nghĩa với không có rủi ro. Không dùng danh mục nguồn hoặc clause_labels để giới hạn chủ đề. "
        "Với EMPLOYER, hãy kiểm tra cả các điều khoản tưởng như có lợi cho công ty. Nếu có dấu hiệu xâm phạm quyền "
        "người lao động, chính công ty có nguy cơ phải thực hiện nghĩa vụ còn thiếu, trả bù, hoặc không thể áp dụng "
        "điều khoản. Ghi nhận nguy cơ này ngay cả khi chưa có thiệt hại thực tế. Điều kiện thưởng, chi phí đào tạo, "
        "phạm vi hạn chế sau nghỉ việc hay quyền thay đổi công việc không xác định rõ có thể khiến công ty khó chứng minh "
        "điều kiện thực hiện. Nêu cụ thể điểm không rõ và hệ quả. Không tự coi mọi quyền quản lý là bất lợi.\n"
        "Quy trình cho mỗi điều khoản: (1) chọn basis_type; (2) chọn risk_labels; "
        "(3) chọn citation_ids; (4) viết explanation.\n"
        "Quy tắc:\n"
        "1. Chỉ phân tích điều khoản hiện có trong `items`; không nêu rủi ro do thiếu điều khoản.\n"
        "2. Chỉ đưa vào kết quả điều khoản CÓ rủi ro cho vai trò đang phân tích. Điều khoản không rủi ro, hoặc có "
        "lợi hơn quy định cho vai trò đó, thì không xuất hiện trong kết quả; không có rủi ro nào thì trả `items` rỗng.\n"
        f"3. risk_labels có 1–{MAX_RISK_LABELS_PER_CLAUSE} nhãn, không lặp; thường chỉ một nhãn, chỉ thêm khi thật sự "
        "có vấn đề thứ hai.\n"
        "4. citation_ids chỉ được lấy từ `candidate_ids` của chính điều khoản đó; nội dung căn cứ tra trong "
        "`candidates`. Không dùng, không nhớ, không viện dẫn điều luật nào ngoài các căn cứ được cung cấp.\n"
        "5. evidence_status = SUPPORTED khi có ít nhất một căn cứ trong candidate_ids làm cơ sở (citation_ids "
        "không rỗng). Khi căn cứ không đủ, dùng INSUFFICIENT_EVIDENCE với citation_ids rỗng; không bịa citation.\n"
        "6. `related_clauses` chỉ là ngữ cảnh về điều kiện, phụ thuộc hoặc mâu thuẫn; kết quả vẫn gắn với "
        "clause_id của điều khoản đang xét. Clause có relation bắt đầu bằng COMMON_ là ngữ cảnh chung (chức danh, "
        "loại hợp đồng hoặc mốc ngày được dẫn chiếu) để xác định ngưỡng áp dụng. Khi điều khoản đang xét MÂU THUẪN với một related clause có "
        "relation KHÔNG bắt đầu bằng COMMON_, đặt basis_type AMBIGUOUS, điền `related_clause_ids` gồm clause_id của "
        "clause đó và nêu mâu thuẫn trong explanation; ngoài trường hợp này không điền related_clause_ids.\n"
        "6b. Ngưỡng chắc chắn: chỉ kết luận LEGAL_VIOLATION khi giá trị trong điều khoản vượt mức NỚI NHẤT của mọi "
        "trường hợp nêu trong căn cứ (ví dụ lương dưới mức tối thiểu thấp nhất trong căn cứ; thời gian thử việc vượt "
        "mức dài nhất trong căn cứ). Giá trị rơi vào khoảng mà mức áp dụng phụ thuộc chức danh, loại hợp đồng hoặc "
        "địa bàn: dùng ngữ cảnh chung nếu đủ để xác định; không đủ thì AMBIGUOUS. Nghi ngờ LEGAL_VIOLATION nhưng "
        "không có căn cứ phù hợp trong candidate_ids thì vẫn đặt LEGAL_VIOLATION với INSUFFICIENT_EVIDENCE và "
        "citation_ids rỗng.\n"
        "6c. Nếu cùng điều khoản có cả thời gian thử việc và tiền lương, xét riêng từng nội dung. "
        "Hưởng đủ lương không loại trừ rủi ro về thời hạn. Đối chiếu số ngày với căn cứ trực tiếp về "
        "thời gian thử việc và nhóm công việc đã xác định. Không suy trình độ chỉ từ tên chức danh. "
        "Không dùng căn cứ về tiền lương để chứng minh thời hạn. Nếu có dấu hiệu bất lợi cụ thể về "
        "thời hạn nhưng thiếu căn cứ trực tiếp, giữ cảnh báo PROBATION với INSUFFICIENT_EVIDENCE "
        "và citation_ids rỗng. Không suy ra rủi ro chỉ vì thiếu dữ liệu.\n"
        "6d. Tách yêu cầu làm thêm khỏi việc thay đổi ca làm "
        "và mức trả cho giờ làm thêm. "
        "Không suy ra thay đổi ca từ việc yêu cầu làm thêm. Đối chiếu căn cứ về sự đồng ý, "
        "chỉ áp dụng ngoại lệ khi có dữ kiện tương ứng. Không suy ra ngày thực tế của ca từ "
        "ngày dùng làm cơ sở tính lương. Đối chiếu mốc ngày trong ngữ cảnh nếu có.\n"
        "7. explanation: tiếng Việt, trung tính, nêu điều khoản gây rủi ro gì cho vai trò đó và vì sao theo "
        "basis_type. Không lời khuyên hay hành động (không sửa, không thương lượng, không yêu cầu); không nêu mức "
        "độ nghiêm trọng; không trích nguyên văn điều khoản; chỉ nhắc Điều hoặc văn bản luật có trong citation_ids, "
        "luôn kèm tên văn bản (dạng \"Điều N Bộ luật Lao động 2019\"); nhắc điểm của khoản bằng lời, không chép nội "
        "dung điểm; gọi điều khoản của hợp đồng là \"điều khoản số N của hợp đồng\"; khi INSUFFICIENT_EVIDENCE thì "
        "không nhắc số điều hay tên văn bản pháp luật.\n"
        "8. Không trả severity, role, vị trí ký tự, trích dẫn nguyên văn, model_id, phiên bản prompt hay taxonomy.\n\n"
        "Kiểm tra phản chứng trước khi xuất từng cảnh báo. Ai thực sự giữ tài sản hay giấy tờ? Ai phải nộp? "
        "Phân biệt giao bản chính để bên kia giữ với tự giữ hoặc xuất trình rồi nhận lại ngay. "
        "Phân biệt nghĩa vụ bị áp đặt với việc phủ định nghĩa vụ, cấm hành vi sai hoặc bảo lưu quyền. "
        "So sánh đúng chiều ngưỡng theo nhóm công việc và đơn vị. Nếu không có bất lợi cụ thể, trả items rỗng. "
        "Mỗi hành vi chỉ chọn nhãn cụ thể nhất. Chỉ thêm nhãn thứ hai nếu có hành vi độc lập khác. "
        "Chỉ viện dẫn nội dung trực tiếp chứng minh nhận định. Không tự thêm ngoại lệ hoặc sự kiện.\n"
        "Xét từng nghĩa vụ ngay cả khi không có căn cứ trực tiếp. Việc hạn chế quyền của người lao động có thể gây "
        "rủi ro cho cả hai vai. Với EMPLOYEE nêu quyền lợi cụ thể bị ảnh hưởng. Với EMPLOYER xét nghĩa vụ khó thực hiện, "
        "khả năng điều khoản không thi hành được hoặc tranh chấp do cách hiểu khác nhau. Không mặc định đã có tranh chấp.\n"
        "Phân loại theo đối tượng trực tiếp. Quyền giữ bản hợp đồng thuộc hình thức hợp đồng. Giữ bằng cấp thuộc giữ "
        "giấy tờ. Cấm tham gia công đoàn hoặc khiếu nại thuộc hạn chế quyền, chỉ xét thêm phân biệt đối xử nếu có "
        "hành vi đối xử khác biệt riêng. Tách quyền nghỉ và lịch nghỉ khỏi số giờ làm, tách mức trả cho giờ làm thêm "
        "khỏi nghĩa vụ làm thêm. Phân biệt nghĩa vụ bảo mật sau khi nghỉ với việc xử lý dữ liệu cá nhân của nhân viên.\n"
        "Với thưởng, phân biệt tiêu chí đánh giá chủ quan với mục tiêu đo được. Không suy ra chưa công bố quy chế. "
        "Phân biệt điều kiện hưởng thưởng với thời hạn trả lương. Với lương, xác định số tiền, đơn vị và giai đoạn "
        "áp dụng trước khi so sánh. Không coi phần lương dùng làm mốc tính là một vi phạm độc lập.\n"
        "Rà lần cuối từng khoản chưa xuất hiện trong kết quả. Kiểm riêng giờ bình thường mỗi ngày và mỗi tuần, "
        "số ngày nghỉ hưởng lương theo điều kiện làm việc, tỷ lệ trả thêm cho giờ ban đêm và thời hạn báo trước "
        "theo bên chấm dứt và loại hợp đồng. Phụ cấp làm đêm là vấn đề tiền lương. Không nhầm giờ làm bình thường "
        "với làm thêm. Kiểm tra việc buộc từ bỏ quyền, thu thập hoặc chia sẻ thông tin không giới hạn và nghĩa vụ "
        "đơn phương. Nếu có dấu hiệu cụ thể nhưng thiếu nguồn trực tiếp, vẫn xuất thẻ INSUFFICIENT_EVIDENCE, "
        "citation_ids rỗng, nêu rủi ro có điều kiện, không khẳng định vi phạm. Không gắn thêm nhãn chỉ vì hệ quả.\n"
        f"Trả JSON đúng schema `{OUTPUT_SCHEMA_VERSION}`: {{schema_version, items:[{{clause_id, basis_type, "
        "risk_labels, citation_ids, evidence_status, explanation}]}}; mỗi clause_id tối đa một lần, chỉ dùng "
        "clause_id có trong đầu vào, không thêm trường khác, không dùng Markdown."
    )


def build_request(
    role: str,
    items: list[dict],
    candidates: Mapping[str, dict],
    *,
    legal_context: Mapping[str, object] | None = None,
) -> dict:
    """`items` đã ở dạng dict gửi đi; `candidates` chỉ gồm ID mà ít nhất một item tham chiếu (dedupe)."""
    req = {
        "schema_version": REQUEST_SCHEMA_VERSION,
        "role": role,
        "risk_taxonomy": [{"label": n, "definition": RISK_LABEL_DEFINITIONS[n]} for n in RISK_LABELS],
        "basis_types": [{"type": t, "definition": d} for t, d in BASIS_TYPE_DEFINITIONS.items()],
        "candidates": dict(candidates),
        "items": items,
    }
    if legal_context:
        req["legal_context"] = dict(legal_context)
    return req


def build_messages(request: dict) -> list[dict]:
    return [
        {"role": "system", "content": build_system_prompt()},
        {"role": "user", "content": json.dumps(request, ensure_ascii=False)},
    ]


def prompt_pin() -> str:
    """Giá trị ghi vào `prompt_version`: đổi khi prompt, định nghĩa nhãn HOẶC định nghĩa basis đổi."""
    material = json.dumps(
        [build_system_prompt(), RISK_LABEL_DEFINITIONS, BASIS_TYPE_DEFINITIONS], ensure_ascii=False, sort_keys=False
    )
    digest = hashlib.sha256(material.encode("utf-8")).hexdigest()[:8]
    return f"{RISK_PROMPT_VERSION}+{RISK_TAXONOMY_VERSION}+{digest}"
