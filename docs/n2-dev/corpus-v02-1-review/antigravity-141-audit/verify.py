from pathlib import Path
from zipfile import ZipFile
from hashlib import sha256
import csv, io, json, re, unicodedata
from collections import Counter
import pymupdf as fitz

downloads = Path("C:/Users/Admin/Downloads")
ant = ZipFile(downloads/"N2_ANTIGRAVITY_CORPUS_DEV_RETURN.zip")
cod = ZipFile(downloads/"N2_CODEX_RISK_DEV_RETURN.zip")
refs = ZipFile(downloads/"N2_BAN_GIAO_AI_TONG_20261206.zip")
def member(z, name):
    return next(p for p in z.namelist() if p == name or p.endswith("/"+name))
def get(z, name):
    return z.read(member(z,name))
def rows(name, z=ant):
    return list(csv.DictReader(io.StringIO(get(z,name).decode("utf-8-sig"))))
def jsonl(name, z=ant):
    return [json.loads(row) for row in get(z,name).decode("utf-8-sig").splitlines() if row.strip()]
def digest(data):
    return sha256(data).hexdigest()
def manifest(z):
    path = next(p for p in z.namelist() if p.rsplit("/",1)[-1] in {"SHA256SUMS","SHA256SUMS.txt"})
    root = path.rpartition("/")[0]
    entries = {}
    for line in z.read(path).decode("utf-8-sig").splitlines():
        key, rel = line.split(maxsplit=1)
        path_name = rel.lstrip("*").removeprefix("./")
        full = f"{root}/{path_name}" if root else path_name
        entries[full] = digest(z.read(full)) == key.lower()
    return {"verified":sum(entries.values()),"wrong":[p for p,x in entries.items() if not x],
            "unlisted":[p for p in z.namelist() if not p.endswith("/") and p not in entries and p != path]}
def norm(s):
    return "".join(c for c in unicodedata.normalize("NFC",s).casefold() if c.isalnum())
def pages(name):
    blob=get(refs,name)
    doc=fitz.open(stream=blob,filetype="pdf")
    texts=[]
    for p in doc:
        lines=p.get_text(sort=True).splitlines()
        texts.append("\n".join(x for x in lines if not re.search(r"CÔNG\s+BÁO",x,re.I) and not re.fullmatch(r"\s*\d+\s*",x)))
    return digest(blob),texts
vb_hash,vb=pages("BLLD_18_VBHN_VPQH_2026_signed.pdf")
orig_hash,orig=pages("BLLD_45_2019_QH14.pdf")
provs={p["citation_id"]:p for p in jsonl("provisions.jsonl")}
new=jsonl("PROVENANCE_NEW.jsonl")
def windows(pgs,num,flank=0):
    for start in range(num-1-flank,num+flank):
        for end in (start,start+1):
            if 0<=start<=end<len(pgs):
                yield (start+1,end+1,norm(" ".join(pgs[start:end+1])))

import yaml
root=Path(__file__).resolve().parent
base=root.parent/"N2_CORPUS68_HOI_QUY_BHXH_20261206"/"dev_corpus"
base_provs=(base/"provisions.jsonl").read_bytes()
base_edges=(base/"edges.jsonl").read_bytes()
base_map=yaml.safe_load((base/"label_map.yaml").read_bytes())
candidate_map=yaml.safe_load(get(ant,"label_map.yaml"))
def flatten(mapping):
    return {(label,cid): weight for label,citations in mapping.items() for cid,weight in citations.items()}
original_mappings=flatten(base_map)
candidate_mappings=flatten(candidate_map)
delta=rows("MAPPING_DELTA.csv")
assert all(candidate_mappings[k]==w for k,w in original_mappings.items())
assert {k:w for k,w in candidate_mappings.items() if k not in original_mappings} == {(m["clause_label"],m["citation_id"]):float(m["weight"]) for m in delta}
assert get(ant,"provisions.jsonl").replace(b"\r\n",b"\n").startswith(base_provs)
assert get(ant,"edges.jsonl").replace(b"\r\n",b"\n").startswith(base_edges)
assert len(provs)==141 and len(base_provs.splitlines())==68
assert len(jsonl("edges.jsonl"))==27 and len(base_edges.splitlines())==10
assert len(delta)==87
checksum_observations={}
for z,location in [(ant,None),(None,base)]:
    blob=(location/"manifest.yaml").read_bytes() if location else get(z,"manifest.yaml")
    for f,h in yaml.safe_load(blob)["checksums"].items():
        payload=(location/f).read_bytes() if location else get(z,f)
        checksum_observations[("baseline/" if location else "candidate/")+f] = ("EXACT" if digest(payload)==h else "LF_ONLY" if digest(payload.replace(b"\r\n",b"\n"))==h else "MISMATCH")
assert "MISMATCH" not in checksum_observations.values(),checksum_observations
assert "ND293" not in "\n".join(provs).upper()

legal_rules=r"""24.1|GIỮ|Dùng cho thỏa thuận ghi thử việc trong HĐLĐ hoặc hợp đồng thử việc riêng. Kiểm khoản 3 nếu HĐLĐ dưới một tháng.
24.2|CÓ ĐIỀU KIỆN|Đối chiếu đủ thời gian thử việc và các điểm a, b, c, đ, g, h khoản 1 Điều 21. Graph hiện chỉ nối c, đ, g.
24.3|GIỮ|Chỉ áp dụng cho HĐLĐ dưới 01 tháng. Giữ ranh giới dưới 01 tháng, loại giấy tờ và thời hạn thực.
25.1|CÓ ĐIỀU KIỆN|Mốc 180 ngày dành cho người quản lý doanh nghiệp theo định nghĩa pháp luật dẫn chiếu. Quy tắc thử việc một lần cho một công việc thuộc câu dẫn, dùng chung cho cả bốn khoản.
25.2|CÓ ĐIỀU KIỆN|Mốc 60 ngày căn cứ yêu cầu trình độ chuyên môn, kỹ thuật của công việc từ cao đẳng trở lên. Xác định yêu cầu công việc trước khi áp mốc.
25.3|CÓ ĐIỀU KIỆN|Mốc 30 ngày căn cứ yêu cầu trình độ trung cấp, công nhân kỹ thuật hoặc nhân viên nghiệp vụ. Xác định nhóm công việc trước.
25.4|CÓ ĐIỀU KIỆN|Mốc 06 ngày làm việc dành cho công việc còn lại sau khi loại ba nhóm trước.
27.1|CÓ ĐIỀU KIỆN|Xác minh đã kết thúc thử việc, kết quả, và thử việc nằm trong HĐLĐ hay hợp đồng riêng để chọn nhánh tiếp tục, ký mới hoặc chấm dứt.
27.2|CÓ ĐIỀU KIỆN|Quyền của hai bên giới hạn trong thời gian thử việc hợp lệ. Cần ngày bắt đầu, kết thúc và tình trạng thử việc.
94.1|GIỮ|Đối chiếu trực tiếp, đầy đủ, đúng hạn. Khi NLĐ không thể nhận trực tiếp, xét người được ủy quyền hợp pháp.
94.2|GIỮ|Cấm NSDLĐ hạn chế hoặc can thiệp quyền tự quyết chi tiêu và ép mua hàng/dịch vụ. Nghĩa vụ của NSDLĐ là căn cứ có thể dùng ở cả hai góc nhìn.
95.1|GIỮ|Đối chiếu tiền lương theo thỏa thuận, năng suất và chất lượng công việc. Khoản này không cho sẵn mức lương tối thiểu.
95.2|CÓ ĐIỀU KIỆN|Đồng Việt Nam là mặc định. Trường hợp NLĐ nước ngoài tại Việt Nam được ghi và trả bằng ngoại tệ. Thiếu dữ kiện quốc tịch thì HOLD kết luận.
95.3|GIỮ|Mỗi lần trả lương cung cấp bảng kê có lương, làm thêm, làm đêm và nội dung/số tiền khấu trừ nếu có.
96.1|GIỮ|Đối chiếu các bên thỏa thuận trả theo thời gian, sản phẩm hoặc khoán. Khoản 3 về hướng dẫn vẫn ngoài candidate.
96.2|GIỮ|Chi tiền mặt hoặc qua tài khoản cá nhân. Với hình thức tài khoản, NSDLĐ trả phí mở tài khoản và chuyển tiền lương.
97.1|CÓ ĐIỀU KIỆN|Lương giờ/ngày/tuần trả sau kỳ làm việc, hoặc gộp theo thỏa thuận tối đa 15 ngày một lần.
97.2|CÓ ĐIỀU KIỆN|Lương tháng trả mỗi tháng một lần hoặc nửa tháng một lần, theo chu kỳ đã thỏa thuận.
97.3|CÓ ĐIỀU KIỆN|Lương sản phẩm/khoán theo thỏa thuận. Chỉ áp tạm ứng hàng tháng khi công việc phải làm trong nhiều tháng.
97.4|CÓ ĐIỀU KIỆN|Chậm tối đa 30 ngày chỉ khi bất khả kháng và đã tìm mọi biện pháp khắc phục. Từ 15 ngày tính ít nhất theo lãi suất luật định.
98.1|HOLD|Câu dẫn chưa có mức trả. Giữ để ghép các điểm a/b/c. Cần rule chọn ngày thường, nghỉ tuần hoặc lễ/nghỉ hưởng lương.
98.1.a|CÓ ĐIỀU KIỆN|Mức 150% áp cho làm thêm ngày thường. Xác định tiền lương theo công việc đang làm và căn cứ tính trước khi định lượng.
98.1.b|CÓ ĐIỀU KIỆN|Mức 200% áp cho làm thêm vào ngày nghỉ hằng tuần thực tế. Cần lịch nghỉ của NLĐ.
98.1.c|HOLD|Chú thích thiếu phần lương ngày lễ, tết hoặc ngày nghỉ có hưởng lương chưa tính vào mức 300% đối với NLĐ hưởng lương ngày. Bổ sung điều kiện căn cứ và lịch có hiệu lực.
98.2|CÓ ĐIỀU KIỆN|Chỉ đối chiếu phần ít nhất 30% của lương làm việc ban đêm. Cần xác định khung giờ đêm theo Điều 106 và lịch làm.
98.3|HOLD|Tóm tắt thiếu cộng cùng khoản 1 và 2 và loại ngày tương ứng của công việc ban ngày. Cần áp đúng căn cứ và có ca đối chứng từng loại ngày.
101.1|GIỮ|Tạm ứng theo thỏa thuận và không tính lãi.
101.2|CÓ ĐIỀU KIỆN|Từ một tuần nghĩa vụ công dân, tối đa một tháng lương và phải hoàn trả số ứng. Tách trường hợp nhập ngũ khỏi tạm ứng theo khoản này.
101.3|CÓ ĐIỀU KIỆN|Tạm ứng ít nhất bằng tiền lương các ngày nghỉ hằng năm khi NLĐ nghỉ hằng năm. Quyền nghỉ và số ngày nghỉ cần căn cứ riêng.
102.1|HOLD|Giữ PENALTY_DEDUCTION_DAMAGES cho bồi thường thiệt hại thuộc Điều 129. Tách nhãn thời hạn/phương thức trả lương và ghép khoản 3 khi xét mức khấu trừ.
102.2|HOLD|Giữ PENALTY_DEDUCTION_DAMAGES cho quyền được biết lý do. Bỏ nhãn PAYMENT_TIMING_METHOD nếu chỉ có căn cứ này.
35.1|HOLD|Câu dẫn truy xuất ngữ cảnh. Phải có điểm quy định thời hạn và kiểm ngoại lệ khoản 2/điểm d trước khi kết luận.
35.1.a|CÓ ĐIỀU KIỆN|45 ngày cho NLĐ với HĐ không xác định thời hạn. Xác định bên chấm dứt, loại HĐ và loại trừ khoản 2/ngành nghề đặc thù.
35.1.b|CÓ ĐIỀU KIỆN|30 ngày cho NLĐ với HĐ từ 12 đến 36 tháng, có kiểm ngoại lệ khoản 2 và ngành nghề đặc thù.
35.1.c|CÓ ĐIỀU KIỆN|03 ngày làm việc cho NLĐ với HĐ xác định thời hạn dưới 12 tháng, có kiểm ngoại lệ khoản 2 và ngành nghề đặc thù.
35.2|HOLD|Câu dẫn danh sách miễn báo trước. Chỉ dùng cùng điểm áp dụng và sự kiện cụ thể.
35.2.a|CÓ ĐIỀU KIỆN|Cần đối chiếu công việc/địa điểm/điều kiện đã thỏa thuận và loại trừ chuyển việc hợp lệ theo Điều 29. Điều 29 chưa có trong candidate.
35.2.b|CÓ ĐIỀU KIỆN|Kiểm trả thiếu/chậm và ngoại lệ Điều 97 khoản 4. Cần số tiền, mốc thanh toán và tình huống bất khả kháng.
35.2.c|CÓ ĐIỀU KIỆN|Phải có dữ kiện hành vi thuộc điểm c như ngược đãi, nhục mạ có ảnh hưởng hoặc cưỡng bức lao động. Giữ đầy đủ các nhóm hành vi.
35.2.d|CÓ ĐIỀU KIỆN|Phải xác định hành vi quấy rối tình dục tại nơi làm việc. Thiếu địa điểm hoặc hoàn cảnh thì HOLD kết luận.
35.2.đ|CÓ ĐIỀU KIỆN|Cần dữ kiện lao động nữ mang thai và điều kiện Điều 138 khoản 1, gồm xác nhận và thủ tục thông báo. Điều 138 khoản 1 chưa có trong candidate.
35.2.e|CÓ ĐIỀU KIỆN|Kiểm tuổi nghỉ hưu tương ứng Điều 169 và thỏa thuận khác nếu có. Điều 169 chưa có trong candidate.
35.2.g|HOLD|Chú thích thiếu hệ quả ảnh hưởng việc thực hiện HĐLĐ. Cần kiểm loại thông tin theo khoản 1 Điều 16 và mối liên hệ với việc thực hiện HĐLĐ.
36.1|HOLD|Câu dẫn các điểm có căn cứ chấm dứt. Cần chọn điểm cụ thể và kiểm giới hạn tại Điều 37 khi có dữ kiện liên quan.
36.1.a|CÓ ĐIỀU KIỆN|Cần tiêu chí trong quy chế đánh giá và tham khảo tổ chức đại diện NLĐ ở cơ sở nếu có, cùng dấu hiệu thường xuyên không hoàn thành.
36.1.b|CÓ ĐIỀU KIỆN|Kiểm điều trị liên tục và chưa hồi phục, theo 12 tháng, 06 tháng hoặc quá nửa thời hạn HĐ tùy loại. Xem khả năng giao kết lại khi hồi phục.
36.1.c|HOLD|Chú thích thiếu điều kiện NSDLĐ đã tìm mọi biện pháp khắc phục nhưng vẫn buộc giảm chỗ làm. Chỉ áp đúng sự kiện nêu trong luật.
36.1.d|CÓ ĐIỀU KIỆN|Cần mốc và thỏa thuận/quy định khác theo Điều 31. Điều 31 chưa có trong candidate. Điểm này thuộc khoản 3 về miễn báo trước.
36.1.đ|CÓ ĐIỀU KIỆN|Kiểm đủ tuổi Điều 169 và thỏa thuận khác nếu có. Điều 169 chưa có trong candidate.
36.1.e|CÓ ĐIỀU KIỆN|Cần 05 ngày làm việc liên tục, tự ý bỏ việc và không có lý do chính đáng. Khoản 3 điều chỉnh yêu cầu báo trước.
36.1.g|HOLD|Chú thích thiếu điều kiện ảnh hưởng việc tuyển dụng. Kiểm danh mục thông tin theo khoản 2 Điều 16 và ảnh hưởng thực tế.
36.2|HOLD|Câu dẫn chỉ chỉ ra các điểm a, b, c, đ, g. Cần point thời hạn. Đọc khoản 3 riêng cho d/e.
36.2.a|CÓ ĐIỀU KIỆN|45 ngày khi HĐ không xác định thời hạn và căn cứ thuộc điểm a/b/c/đ/g. Ưu tiên kiểm điểm c của khoản 2 khi lý do là ốm/tai nạn và điểm d khi ngành nghề đặc thù.
36.2.b|CÓ ĐIỀU KIỆN|30 ngày khi HĐ 12–36 tháng và căn cứ thuộc nhóm phải báo trước. Kiểm lý do ốm/tai nạn và ngành nghề đặc thù trước khi áp.
36.2.c|CÓ ĐIỀU KIỆN|03 ngày làm việc cho HĐ dưới 12 tháng hoặc căn cứ ốm đau/tai nạn điểm b khoản 1. Kiểm ngành nghề đặc thù và miễn báo trước.
36.3|CÓ ĐIỀU KIỆN|Miễn báo trước riêng khi đã xác lập Điều 36 khoản 1 điểm d hoặc e. Cần căn cứ điểm tương ứng và dữ kiện.
40.1|CÓ ĐIỀU KIỆN|Hệ quả về trợ cấp thôi việc chỉ khi đã xác lập NLĐ đơn phương chấm dứt trái pháp luật theo Điều 39.
40.2|CÓ ĐIỀU KIỆN|Tách nửa tháng tiền lương và phần tương ứng ngày không báo trước. Cần kết luận Điều 39, mức lương HĐ và ngày thiếu thực tế.
40.3|CÓ ĐIỀU KIỆN|Chỉ khi NLĐ đơn phương trái luật có chi phí đào tạo thuộc Điều 62. Điều 62 chưa có trong candidate. Chưa kết luận khoản tiền khi thiếu chứng từ hoặc căn cứ.
41.1|HOLD|Bản tóm tắt dồn nhiều nhánh dưới CERTAIN. Tách nghĩa vụ nhận lại, lương và bảo hiểm thời gian không được làm việc, bồi thường tối thiểu, ngày báo trước thiếu, xử lý trợ cấp đã nhận và trường hợp không còn vị trí.
41.2|CÓ ĐIỀU KIỆN|Chỉ khi NLĐ không muốn tiếp tục làm việc. Tính thêm trợ cấp Điều 46 nếu đủ điều kiện, ngoài khoản theo Điều 41.1.
41.3|HOLD|Tóm tắt thiếu NLĐ đồng ý. Cần cả hai điều kiện và tách khoản thỏa thuận thêm khỏi Điều 41 khoản 1 và trợ cấp Điều 46.
46.1|CÓ ĐIỀU KIỆN|Cần đúng căn cứ chấm dứt Điều 34, đủ 12 tháng, loại trừ đủ điều kiện hưởng lương hưu và Điều 36.1.e. Điều 34 chưa có trong candidate.
46.2|CÓ ĐIỀU KIỆN|Tính thời gian thực tế trừ thời gian tham gia BHTN và thời gian đã chi trợ cấp. Công thức cần đi cùng điều kiện hưởng và hướng dẫn.
46.3|CÓ ĐIỀU KIỆN|Lương bình quân 06 tháng liền kề trước thôi việc chỉ là cơ sở tính, cần lịch sử lương HĐ và khoản 1–2.
47.1|CÓ ĐIỀU KIỆN|Cần đủ 12 tháng và mất việc thuộc khoản 11 Điều 34. Mỗi năm 01 tháng lương và tối thiểu 02 tháng. Điều 34 chưa có trong candidate.
47.2|CÓ ĐIỀU KIỆN|Xác định thời gian thực tế, thời gian BHTN, thời gian đã chi trợ cấp. Ghép khoản 1 và hướng dẫn có hiệu lực.
47.3|CÓ ĐIỀU KIỆN|Lương bình quân 06 tháng liền kề trước mất việc chỉ là cơ sở tính, cần lịch sử lương HĐ và khoản 1–2.
48.1|CÓ ĐIỀU KIỆN|14 ngày làm việc là hạn thông thường. Chỉ cho kéo dài tới 30 ngày (luật không ghi ngày làm việc ở mốc này) với đúng bốn nhóm ngoại lệ.
48.2|HOLD|Chú thích cần giới hạn quy tắc ưu tiên vào doanh nghiệp/hợp tác xã chấm dứt hoạt động, giải thể hoặc phá sản. Không dùng xác định thứ tự cho mọi ca nghỉ việc.
48.3|HOLD|Câu dẫn chưa nêu nghĩa vụ. Chỉ sử dụng làm ngữ cảnh cho điểm a và b.
48.3.a|HOLD|Giữ TERMINATION_SETTLEMENT về xác nhận thời gian đóng và trả bản chính đã giữ khi chấm dứt. Tách DEPOSIT_DOCUMENT_HELD và SOCIAL_INSURANCE nếu suy ra hành vi giữ ban đầu hoặc chưa đóng.
48.3.b|CÓ ĐIỀU KIỆN|Chỉ khi NLĐ yêu cầu bản sao tài liệu quá trình làm việc. NSDLĐ chịu chi phí sao, gửi."""
def full_id(tag):
    art,cl,*p=tag.split(".")
    return f"BLLD2019:art{art}:cl{cl}"+(f":pt{p[0]}" if p else "")
judgments={full_id(tag):(decision,note) for tag,decision,note in
           (line.split("|",2) for line in legal_rules.splitlines())}
assert set(judgments)==set(provs)-{json.loads(l)["citation_id"] for l in base_provs.splitlines()}

review_maps=[]
for m in delta:
    cid,label=m["citation_id"],m["clause_label"]
    state,note=judgments[cid]
    if cid.startswith("BLLD2019:art27:") and label=="TERMINATION":
        state,note="HOLD","Tách luồng kết thúc/hủy trong thử việc khỏi chấm dứt HĐLĐ thông thường. Chỉ cho cảnh báo thử việc sau khi xác định trạng thái và mốc thử việc."
    if cid.startswith("BLLD2019:art98:") and label=="WORKING_TIME":
        state,note="HOLD","Điều 98 điều chỉnh tiền lương. Có thể làm căn cứ bổ trợ nếu vấn đề là tiền làm thêm/làm đêm. Cần Điều 105–107 và dữ kiện để xét thời giờ, đồng ý và giới hạn."
    if label=="LEAVE":
        state,note="HOLD","Điều 101 khoản 3 chỉ tính tạm ứng khi đã xác lập nghỉ hằng năm. Tách REST_AND_LEAVE và dùng căn cứ nghỉ riêng."
    if label=="COMPENSATION_BENEFITS" and cid in [full_id(k) for k in ("46.1","47.1","48.1")]:
        state,note="HOLD","Bổ trợ cho trợ cấp/quyết toán khi chấm dứt. Cần kiểm điều kiện chấm dứt ở bước chọn căn cứ, tránh nhiễu truy vấn lương khi HĐ còn hiệu lực."
    review_maps.append(dict(m,disposition=state,technical_review=note))
assert len({(m["citation_id"],m["clause_label"]) for m in review_maps})==87

review_nodes=[]
deferred=[]
for m in new:
    cid=m["citation_id"]
    if cid not in provs:
        deferred.append(cid)
        continue
    n=norm(provs[cid]["content"])
    i,j=m["page_start"],m["page_end"]
    vmatch=n in norm(" ".join(vb[i-1:j]))
    origmatch=[(a,b) for a,b,x in windows(orig,i+1,1) if n in x]
    assert vmatch and origmatch
    # Verify the article boundary as well as the row text. Repeated short chapeaux can match elsewhere.
    article=int(provs[cid]["article"])
    for page_set in (vb,orig):
        section="\n".join(page_set)
        headings=list(re.finditer(r"(?m)^[ \t]*Điều\s+(\d+)\.\s+\S",section))
        regions=[section[m.end():headings[idx+1].start()] for idx,m in enumerate(headings[:-1])
                 if int(m[1])==article and int(headings[idx+1][1])==article+1]
        assert any(n in norm(region) for region in regions),cid
    ostart,oend=min(origmatch,key=lambda pair:(pair[1]-pair[0],pair[0]))
    assert i+21==m["congbao_page_start"] and j+21==m["congbao_page_end"]
    assert m["sha256"]==vb_hash and m["original_pdf_sha256"]==orig_hash
    assert m["effective_from"]==provs[cid]["effective_from"]=="2021-01-01"
    assert m["effective_to"]==provs[cid]["effective_to"] is None
    states=[k["disposition"] for k in review_maps if k["citation_id"]==cid]
    state,note=judgments[cid]
    held=[k["clause_label"] for k in review_maps if k["citation_id"]==cid and k["disposition"]=="HOLD"]
    decision="HOLD" if held else ("CÓ ĐIỀU KIỆN" if "CÓ ĐIỀU KIỆN" in states else "GIỮ")
    group="Thử việc" if article in (24,25,27) else ("Tiền lương" if article>=94 else "Chấm dứt và trợ cấp")
    review_nodes.append(dict(
        citation_id=cid,group=group,disposition=decision,source_status="KHỚP HAI PDF SAU CHUẨN HÓA",
        review_date="2026-12-06",effective_from=m["effective_from"],effective_to="",
        consolidated_pdf_pages=f"{i}-{j}",congbao_pages=f"{i+21}-{j+21}",original_pdf_pages=f"{ostart}-{oend}",
        original_url=m["original_law_url"],original_sha256=orig_hash,
        consolidated_url=m["source_url"],consolidated_sha256=vb_hash,
        mappings_held="|".join(held),notes=note))
assert len(review_nodes)==73 and len(deferred)==6
assert {x["citation_id"] for x in review_nodes}==set(judgments)

review_edges=[]
for e in jsonl("edges.jsonl")[10:]:
    f,t=e["from_citation_id"],e["to_citation_id"]
    assert f in provs and t in provs
    state,note="GIỮ","Có dẫn chiếu rõ trong nguyên văn. Dùng làm liên kết lấy thêm ngữ cảnh và vẫn xét điều kiện của nút đích."
    if f==full_id("24.2"):
        state,note="CÓ ĐIỀU KIỆN","Đích được gọi tên trong Điều 24 khoản 2. Graph mới nối c, đ, g. Cần làm rõ phần chưa có a, b, h trước khi dùng kiểm đủ nội dung hợp đồng thử việc."
    if t==full_id("98.1"):
        state,note="CÓ ĐIỀU KIỆN","Dẫn chiếu đúng khoản 1. Node đích chỉ là câu dẫn nên phải mở ra đúng điểm a/b/c theo ngày làm thêm khi tính tiền."
    if f==full_id("102.1"):
        state,note="HOLD","Khoản 1 Điều 102 dẫn Điều 129 ở cấp điều. Cạnh Graph gắn từng khoản và mặc định dùng như dẫn chiếu trực tiếp cần giới hạn theo loại thiệt hại và kiểm bộ Điều 129."
    review_edges.append(dict(e,disposition=state,notes=note))
assert len(review_edges)==17

def write_csv(name,data):
    with (root/name).open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]))
        w.writeheader()
        w.writerows(data)

for z in ant,cod:
    integrity=manifest(z)
    assert not integrity["wrong"] and not integrity["unlisted"]
freeze=json.loads(get(cod,"FREEZE_NEW.json"))
assert all(digest(get(cod,k))==v for k,v in freeze.items())
cod_scores=rows("SCORE_AB.csv",cod)
oracle=jsonl("ORACLE_NEW.jsonl",cod)
cod_summary=json.loads(get(cod,"SUMMARY_AB.json"))
arms={arm:dict(Counter(row["status_"+arm] for row in cod_scores)) for arm in "ABC"}
assert arms==cod_summary["per_arm"] and len(cod_scores)==len(oracle)==24 and len({(r["case_id"],r["role"]) for r in cod_scores})==24
paired=[r for r in cod_scores if r["comparison"]=="MATCHED"]
assert len(paired)==cod_summary["matched"]
assert {arm:sum(r["status_"+arm]=="PASS" for r in paired) for arm in "AB"}==cod_summary["matched_pass"]
api=json.loads(get(cod,"API_SMOKE.json"))
assert digest(get(cod,"API_SYNTHETIC.docx"))==api["document_sha256"]
assert (api["upload_http"],api["final_http"],api["guard_calls"])==(201,200,0)

counts={name:dict(Counter(x["disposition"] for x in data)) for name,data in
        [("provisions",review_nodes),("mappings",review_maps),("edges",review_edges)]}
counts["clusters"]={group:dict(Counter(x["disposition"] for x in review_nodes if x["group"]==group))
                   for group in sorted({x["group"] for x in review_nodes})}
write_csv("RA_73_PROVISION.csv",review_nodes)
write_csv("RA_87_MAPPING.csv",review_maps)
write_csv("RA_17_CANH.csv",review_edges)
receipt=dict(review_date="2026-12-06",baseline_fix68_manifest_sha256=digest((base/"manifest.yaml").read_bytes()),
    candidate_manifest_sha256=digest(get(ant,"manifest.yaml")),antigravity_archive_sha256=digest(Path(ant.filename).read_bytes()),
    codex_archive_sha256=digest(Path(cod.filename).read_bytes()),antigravity_integrity=manifest(ant),codex_integrity=manifest(cod),
    consolidated_pdf_sha256=vb_hash,original_pdf_sha256=orig_hash,dual_pdf_match=73,counts=counts,manifest_file_checks=checksum_observations,baseline_prefix_match="LF_NORMALIZED",
    deferred_outside_73=deferred,codex_ab=cod_summary,codex_fixture_hashes=freeze,
    codex_api_scope={k:api[k] for k in ("scope","upload_http","final_http","guard_calls")})
(root/"BIEN_NHAN.json").write_text(json.dumps(receipt,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
print(json.dumps(counts,ensure_ascii=False))
