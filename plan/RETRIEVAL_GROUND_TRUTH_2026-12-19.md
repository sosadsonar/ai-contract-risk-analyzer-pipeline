# Kế hoạch xây dựng Ground Truth cho retrieval

> [A07–A10 · Khóa Dev ngoại tuyến cho B01](../evaluation/milestone_a_v1/README.md) · 20/12/2026. Đủ 30 tệp D1/D2. TF-IDF D2 Top 5 OFF → ON 5 → 5/30, N2 OTHER 8 → 8/30. Qwen Dev50 29 → 29/50. 250 nhãn cục bộ chỉ là đề xuất. Chưa có oracle D2, Gemini hay xác nhận B08.

Ngày 19/12/2026 · Milestone A · Phạm vi Dev · **Đã có dữ liệu AI đề xuất, chưa có Gold mới do người xác minh**

> **Cập nhật 20/12/2026.** [GT06–GT07 đã khóa Dev50 v1](../evaluation/ground_truth_v1/README.md) theo quyết định dùng PROVISIONAL_DEV. [Baseline A06](../evaluation/MILESTONE_A_BASELINE.md) đạt 37/50 → 36/50 ở Top 5 và 39/50 → 37/50 ở Top 8 với nhãn AI. Hai lượt AI đồng thuận, chưa có Gold mới do người xác minh. A07 đã đo TF-IDF. Chưa đủ điều kiện B08. Giữ retrieval mặc định.

**Mốc trước khi khóa Dev50.** Đã tạo 40 ca Dev, 30 ca Test tổng hợp chưa chạy xếp hạng và 8 ca đối chứng. Đã ghim 62 ID đích, kiểm tra phiên bản và chạy mốc Dev. Bộ này thay lô thử dự kiến ở §4 cho mục đích phát triển offline. Giao A01–A04 trên Dev và X-25, không đọc thư mục Test để tuning. Có thể so sánh thử nghiệm ngoại tuyến theo §5 của kế hoạch chính. GT01–GT02 tiếp tục riêng khi có gói N2. Chưa đóng A07, B08 hay nghiệm thu bằng dữ liệu tổng hợp.

Đây là quy trình dữ liệu cho A06, A07 và phần khóa tập của A10 trong [kế hoạch kỹ thuật](./RETRIEVAL_AUDIT_AND_PLAN_2026-12-18_SQLITE_NUMPY.md). Khi khôi phục Gold lịch sử, bắt đầu bằng **GT01 và GT02**. Hai việc này chỉ cần kiểm kê và đối chiếu, có thể làm trong khi A01–A05 đo baseline. Mỗi lần giao một phạm vi cụ thể. Không mở T1/T2, chạy LLM, sửa code, cập nhật submodule hay thay corpus trong các việc chuẩn bị dữ liệu.

## 1. Sản phẩm cần bàn giao

Một bộ Dev có thể trả lời câu hỏi “Với đoạn đã che này, tại ngày phân tích này, căn cứ cụ thể nào cần lọt vào Top 5?”. Có ba nhóm kết quả, báo riêng.

| Nhóm | Dùng để làm gì | Khi nào được dùng |
|---|---|---|
| Hồi quy đã biết | Kiểm tra lại thứ hạng, độ nhạy nhãn, ca từng mất sau Graph | Có ngay gói 27 ID và Exact5, theo phạm vi bàn giao. X-25 nằm trong 27 ID. Không tính vào Gold mới. |
| Dev đã xác minh | So sánh phương án trên D2, chẩn đoán riêng D1, bổ sung ca tổng hợp đã duyệt khi thiếu độ phủ | Đủ nguồn, quyền, đáp án, ngày, phiên bản, kiểm tra và biên bản khóa. |
| Dev xác nhận độc lập | Xác nhận phương án đã chọn tại B08 | Khác họ nguồn với dữ liệu đã dùng để chọn phương án, khóa trước khi tuning, chưa xem hạng. Thiếu nguồn độc lập thì ghi chưa có tập xác nhận. |

M8 chính thức vẫn thuộc T2 sau khi khóa hệ thống. Không đặt ngưỡng nghiệm thu T2 cho một lô Dev. Quy tắc theo [BRD §8.2–8.4](../docs/BRD_AI_Labor_Contract_Risk_Analyzer_v0.6.md) và [bộ chấm hiện tại](../ai_pipeline/eval/metrics/retrieval.py).

## 2. Dùng lại nguồn nào

| Nguồn và bằng chứng | Dùng ngay | Việc còn thiếu hoặc giới hạn |
|---|---|---|
| [D1 clauses v06](../ai_pipeline/data/data/processed/clauses_v06.csv), [script D1/D2](../scripts/measure_m8_dev.py) | HDLD001–004 có 183 điều khoản, dùng kiểm danh mục và nối ID. Có báo cáo cũ 14 dòng D1, 60 dòng D2. | Lấy lại gói hạn chế ở §3. Nhãn clause và điểm cũ không suy ra citation chuẩn. Không dùng HDLD005 làm D1. |
| `C:/Temp/input_data_for_retrieval_benchmarking/TO_TU.md`, `queries.json`, `config.json`, `baseline.json` | 27 ID, 26 câu, 108 kết quả. Kiểm tra độ nhạy nhãn tại 08/12/2026. Hai ca DOC cùng câu. [5 đích X-25](../scripts/m8_dev_references.json) chỉ là `PROVISIONAL_DEV`. | N2 ghi rõ không dùng gói này làm Gold hay công bố. Không gán thêm 22 đáp án rồi coi đây là Gold. Không suy đáp án từ Top 8. |
| [Exact5](../evaluation/fixtures/n2_exact5/expected-risk.md) | Đối chiếu R1–R5 trong [score.csv](../reports/evaluation/n2_exact5_2026-12-19/score.csv) và [retrieval_delta.csv](../reports/evaluation/n2_exact5_2026-12-19/retrieval_delta.csv) tại 18/12/2026. | Một hợp đồng, bốn lượt đã xem hạng. Dùng làm hồi quy. [Kho 368](../data/legal_corpus_v3_draft/manifest.yaml), mapping và cạnh đề xuất chỉ là nhánh thử cục bộ. |
| [88 tình huống, chỉ mục và quy trình N2](../ai_pipeline/data/research/n2_coverage_20261210/ANNOTATION_PROTOCOL.md) | Tận dụng cấu trúc bảng, thống kê độ phủ ý định, cách quản lý họ nguồn, mẫu giao ca và phân xử. | 0/88 có citation xác nhận. `ANNOTATION_TASKS.csv` và `ANNOTATOR_DECISIONS.csv` mới có tiêu đề. Phạm vi hiện tại chỉ cho metadata và protocol cục bộ. Chưa giao gán nhãn, chạy model, làm Gold hay công bố. |
| [96 hợp đồng tổng hợp](../ai_pipeline/data/research/n2_review21_20261213/README.md) | Dùng chỉ mục 21 nhóm để rà khoảng trống. 12 + 54 + 18 + 12 cùng một họ soạn thảo. | Chưa được duyệt để chia tập, đo hoặc huấn luyện. Không sao chép hoặc diễn đạt lại để lách phạm vi. Nếu mở quyền, xác minh cả quan hệ với 88 ca, giữ nguyên họ. |
| [V2](../data/legal_corpus_v2_draft/manifest.yaml) | Mốc so sánh chính 192 mục, 71 cạnh. Ghim manifest, provisions, label map, edges và ngày. | Kiểm trạng thái phát hành từ manifest và biên bản, không suy từ tên thư mục. Không đổi ID chuẩn theo kho đang thử hoặc coi một mapping là xác nhận pháp lý. |

## 3. GT01–GT02 · Khôi phục dữ liệu hiện có trước khi soạn mới

**GT01 · Agent kiểm kê.** Lập `inventory.csv` và `gaps.md` chỉ chứa metadata được phép. Mỗi nguồn có ID, phiên bản, hash, phạm vi sử dụng, số dòng, số đơn vị duy nhất, họ nguồn, đã xem đáp án/hạng chưa, trạng thái duyệt và phần thiếu. Kiểm tra trùng chính xác, biến thể gần giống, cùng tài liệu mẹ, cùng lỗi khác vai và cùng câu khác nhãn. Không cộng các nhóm chưa kiểm tra độc lập. Tách quyền đọc, gán nhãn, chạy model và công bố.

**GT02 · Agent đối chiếu gói D1/D2.** Kiểm đường dẫn dưới `<data-root>/data/intake/restricted/` tại vùng dữ liệu được phép. Nếu thiếu, bàn giao danh mục dưới đây cho Tú để lấy đúng gói từ người giữ dữ liệu. Không yêu cầu gửi nội dung hợp đồng qua chat hoặc đưa vào Git.

| Gói cần tìm | Kiểm tra trước khi dùng |
|---|---|
| `D1_m1_runtime_predictions_v01`, `D1_m1_gold_v01`, `D1_clause_label_gold_v01`, `D1_m2_risk_gold_v03` | Canonical NFC, span, nhãn và risk Gold của HDLD001–004. Nối đúng 183 ID nhãn và truy nguyên 14 dòng citation lịch sử. |
| `D2_candidate_v01`, `D2_candidate_v02`, `D2_segmentation_gold_v02`, `D2_injection_gold_v01` | Manifest cha/con, hash bản gốc và bản chèn, span sau chèn, ID lỗi, vai, nhãn, citation và bằng chứng hai người xác minh. Đối chiếu 30 lỗi theo 4 tài liệu (8/8/7/7). |
| Gold nhãn clause D2 và gói review đã ký | Chỉ cần cho phép đo với nhãn chuẩn D2 qua `--d2-gold-dir` và `--d2-review-packet`. Thiếu cặp này vẫn có thể dùng Gold lỗi chèn đã xác minh với nhãn dự đoán nếu đủ các nguồn bắt buộc. |

Giữ mốc lịch sử `2026-11-12` của script. Với mỗi ID chuẩn, kiểm đúng phiên bản và hiệu lực trong kho dùng để đo. Ghi bảng đối chiếu nếu kho cũ và V2 khác đơn vị Điều/Khoản/Điểm. Không tự thay bằng cha, con hoặc ID gần nghĩa. Nếu cần đổi ngày hoặc đích, lập phiên bản riêng và duyệt lại các ca bị ảnh hưởng.

**Đầu ra GT02** gồm danh sách tệp đủ/thiếu, kết quả nối nguồn, số lỗi xác minh được, bảng lệch ID, ca cần duyệt lại. Giữ 74 dòng để đối chiếu lịch sử. Script nhân mỗi lỗi D2 thành hai dòng, nên bảng ra quyết định dùng một dòng cho mỗi lỗi gốc, không dựa vào chỉ số dòng hoặc tự suy vai từ hai bản sao. Nếu không có ID lỗi bền vững, dùng locator bất biến trong bản Gold đã ghim hash. Không tự tạo Gold D2 thay thế khi thiếu gói.

## 4. GT03–GT05 · Bổ sung đúng phần thiếu

**GT03 · Ma trận độ phủ.** Sau GT01 và kiểm kê A05, lập `coverage.csv` theo chủ đề, họ nguồn, đích, loại ca, tình trạng kho, ngữ cảnh cần thiết và mức duyệt. Tách số ca dự kiến, đã xác minh, bị chặn và đủ điều kiện chấm. Cập nhật khi GT02 có dữ liệu. Ưu tiên chủ đề chưa có ca đáng tin cậy. Nếu đã đủ thì không soạn lại. Không chọn ca xác nhận dựa trên hạng hiện tại.

**Đề xuất lô thử tối đa 12 ca**, để kiểm quy trình và giới hạn khối lượng review. Đây là dự toán, không phải cỡ mẫu đủ để kết luận. Chỉ tạo mới từ quy định trong kho đã kiểm và dữ kiện giả độc lập, hoặc dùng nguồn có quyền phù hợp. Không lấy câu, nhãn kỳ vọng hay tình tiết đặc thù của gói bị hạn chế.

| Nhóm | Số ca đề xuất | Nội dung cần phân biệt |
|---|---:|---|
| Đích rõ | 4 | Một ca mỗi nhóm giữ giấy tờ, thử việc, trả lương làm thêm, kỷ luật. Kiểm tra trước rằng V2 có đơn vị căn cứ phù hợp. |
| Diễn đạt khác | 2 | Cùng dữ kiện pháp lý, ít từ khóa trùng luật. Giữ cùng họ và cùng tập với ca gốc. |
| Cần ngữ cảnh | 2 | Thông tin công việc nằm ở khoản khác, hoặc giờ làm và cách trả lương nằm ở hai đoạn. Đánh dấu điều kiện cần để xác định được đích. |
| Đối chứng | 2 | Phủ định, cho đối chiếu bản sao hoặc điều kiện gần giống nhưng kết luận khác. Phân biệt căn cứ liên quan với kết luận có vi phạm. |
| Chưa thể xác định | 2 | Một ca thiếu dữ kiện và một ca kho thiếu căn cứ. Tách nguyên nhân, không gán ID giả. |

Không mặc định có 12 ca M8. Ca mới có một đích đã duyệt mới vào tập chấm có đích. Nếu chưa có gói D1/D2, lô này chỉ hỗ trợ thử offline. Muốn có Dev xác nhận độc lập, cần thêm nguồn hoặc họ soạn thảo thực sự độc lập và người giữ tập chưa lộ hạng. Chia theo họ trước khi sinh biến thể. D1 và D2 cùng gốc luôn cùng nhóm. Mọi ca dùng để sửa quy tắc hoặc từng xem hạng đều thuộc Dev phát triển/hồi quy.

**GT04 · Chuẩn bị phiếu duyệt.** Agent tạo mã mù, chỉ dẫn đến nguồn được phép, ngày, phạm vi đoạn, ngữ cảnh và vai cần xét. Phiếu độc lập không có tên gợi đáp án, nhãn dự kiến, ID đề xuất, điểm, thứ hạng hay quyết định người khác. Lưu bảng nối mã riêng. Khi cần tra căn cứ, người duyệt được xem toàn kho và văn bản nguồn đã kiểm, không giới hạn ở Top 8 do retriever trả về.

**GT05 · Người duyệt xác nhận.** Giữ nguyên các bản Gold có đủ biên bản và nguồn khớp. Chỉ đưa ca mới, ca đổi phạm vi hoặc ca mâu thuẫn vào hàng chờ. Áp dụng BRD §8.4 cho lỗi chèn, hai thành viên xác minh với văn bản luật. Với nguồn thuộc quy trình N2, sau khi đủ quyền, áp dụng hai người gán độc lập và người phân xử riêng theo protocol. Agent chuẩn bị và đối chiếu, không tự ký. Một lượt rà kỹ thuật của Tú chỉ tạo bản Dev tạm nếu chưa đủ xác minh.

| Người duyệt cần trả lời cho mỗi ca | Ghi nhận |
|---|---|
| Đoạn nào và dữ kiện nào quyết định? | Xác nhận điều khoản chính, vai nếu có, ngữ cảnh liên quan, ngày sự kiện, dữ kiện thiếu. |
| Căn cứ nào trực tiếp xử lý vấn đề? | Một ID chính, phiên bản, Điều/Khoản/Điểm, bằng chứng nguồn, hiệu lực, ngoại lệ và lý do ngắn. Lưu căn cứ hỗ trợ riêng. |
| Nếu chưa chốt được đích thì vì sao? | Thiếu dữ kiện, thiếu kho, nhiều đích chưa phân xử, sai span hoặc ngoài phạm vi. Không ép chọn. |
| Có chấp nhận ca này cho mục đích đã ghi? | Quyết định, người, thời điểm, phiên bản, bằng chứng. Khóa riêng từng bản đầu trước khi so sánh. Ghi phân xử bằng bản mới. |

## 5. GT06 · Tách đầu vào, đáp án và kiểm tra

Đây là mô tả dữ liệu logic cho Dev, không thay schema sản phẩm. Dùng lại dữ liệu nguồn theo tham chiếu, không tạo kho văn bản mới. Chỉ lưu hồ sơ chi tiết ở vùng được phép. Báo cáo chia sẻ chỉ có ID ẩn danh, hash được phép, phiên bản và số liệu tổng hợp.

| Thành phần | Trường tối thiểu và nơi sử dụng |
|---|---|
| Danh mục nguồn riêng | `case_id`, `error_id` nếu có, `source_document_id`, `family_id`, `split`, phiên bản và hash nguồn, locator, span chính và liên quan, quyền. Bộ điều phối dùng để dựng đầu vào và nhóm kết quả. |
| Đầu vào lúc chạy | Đoạn đã che trong RAM, nhãn theo chế độ đã khóa, `analysis_date`. Bộ điều phối giữ ID mù để nối kết quả. Không đưa vai, ý định soạn ca, tên case gợi đáp án, ID luật, nhãn risk hay dữ liệu review vào retriever. |
| Đáp án riêng | `case_id`, `gold_citation_id` duy nhất khi đủ điều kiện, phiên bản nguồn luật, tình trạng độ phủ theo kho, căn cứ hỗ trợ, lý do hoãn, tham chiếu quyết định. Chỉ bộ chấm mở sau xếp hạng. |
| Biên bản khóa | Phiên bản bộ đo, hash các thành phần, ngày, corpus/graph, nguồn nhãn, nhóm nguồn, số ca theo trạng thái, danh sách ngoại lệ, người duyệt và phạm vi dùng. |

Kiểm bắt buộc trước khóa:

1. Nối được nguồn và đích theo ID, không trùng lỗi, không giao họ giữa hai tập, không lẫn T1/T2. Giữ bản NFC và offset Unicode code point `[start,end)`, kiểm mask giữ độ dài. Không tự tạo span toàn đoạn cho vignette.
2. Một đích chính được chấm bằng khớp chính xác ID như `RetrievalCase`. Không cộng điểm cho căn cứ hỗ trợ, cha/con, nhãn đúng hoặc dẫn chứng gần nghĩa. Nếu nhiều đích ngang nhau chưa phân xử, hoãn ca mới trước khi khóa.
3. Phân biệt **đích đã khóa nhưng kho thiếu/hết hiệu lực** với **ca mới chưa xác định được đích**. Trường hợp đầu giữ trong mẫu số đã khóa, báo trượt và lý do, không thêm căn cứ ngoài kho. Trường hợp sau báo riêng, không đưa ID rỗng vào scorer. Không dùng danh sách retrieval rỗng làm tiêu chí duy nhất cho ca đối chứng. Khi pipeline thiếu căn cứ, kiểm riêng `INSUFFICIENT_EVIDENCE`.
4. Đảm bảo thay đáp án không đổi hạng. Đối chiếu OFF/ON cùng đầu vào, tối đa 8 ID hợp lệ duy nhất, cờ fallback, Recall@5, Recall@8 và ca được/mất. Kiểm tra kỹ thuật chưa có thì giao A02–A04, không tự tuyên bố đã đạt. Chỉ chạy trên tập được phép sau khi khóa, không xem hạng Dev xác nhận trước B08.
5. Báo D1, D2 duy nhất, synthetic và hồi quy riêng. Công bố số cụm nguồn và giới hạn suy rộng. Không ghép điểm TF-IDF, nhãn cung cấp, nhãn chuẩn và nhãn model. Không chọn cấu hình nếu chỉ có bộ hồi quy.

## 6. GT07 · Chốt phiên bản và giao lại cho kế hoạch chính

| Mốc | Agent bàn giao | Tú cần quyết định |
|---|---|---|
| Sau GT01–GT02 | Danh mục nguồn, quyền, phần thiếu, đối chiếu phiên bản và danh sách lệch | Xác nhận nơi lấy gói D1/D2, phạm vi được phép và người phụ trách dữ liệu. Không cần đọc lại mọi ca đã duyệt. |
| Sau GT03–GT04 | Ma trận độ phủ, đề xuất ca mới, danh sách họ và phiếu mù | Duyệt phạm vi lô thử, người xác minh và người giữ tập độc lập. Người sẽ gán mù không xem bảng nối đáp án. |
| Sau GT05–GT06 | Danh sách bất đồng, bằng chứng xác minh, ngoại lệ, thống kê và biên bản khóa | Chốt các quyết định thuộc thẩm quyền, chuyển tranh chấp căn cứ cho người phân xử, xác nhận phiên bản Dev và phần chưa đủ điều kiện. |

**Điều kiện bàn giao.** Mỗi ca tính điểm có nguồn được phép, một đích đã xác minh, ngày, nhóm nguồn và lịch sử duyệt. Ca chưa đủ điều kiện có lý do và chủ thể xử lý. Khóa phiên bản trước khi xem hạng. Thay đổi sau khóa tạo phiên bản mới và ghi chênh lệch, không sửa hồi tố để tăng điểm. Nếu thiếu gói D2 hoặc thiếu tập độc lập, ghi rõ A07 hoặc B08 chưa đủ bằng chứng. Đưa dữ liệu đủ điều kiện về A06/A07, đo A08–A09 rồi khóa cấu hình ở A10.

## 7. Mẫu giao việc đầu tiên

> Đọc AGENTS.md, overview retrieval và §5 Milestone A của kế hoạch kỹ thuật. Thực hiện GT01–GT02 theo `plan/RETRIEVAL_GROUND_TRUTH_2026-12-19.md`. Kiểm kê hai thư mục dự án, đối chiếu gói D1/D2 với `scripts/measure_m8_dev.py`, phân biệt nguồn được phép, hồi quy và ứng viên. Bàn giao inventory và báo cáo thiếu dữ liệu chỉ chứa metadata được phép. Không mở T1/T2, không đọc nội dung hạn chế ngoài phạm vi được cấp, không chạy model, không sửa code, corpus hoặc submodule, không tự gán Gold. Thiếu gói nào ghi rõ đường dẫn và phần việc vẫn làm được.
