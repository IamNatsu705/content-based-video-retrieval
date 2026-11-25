"""Render the six-group similarity experiment JSON into a readable Markdown report."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path


NAMES = {
    "fusion_euclidean": "A–F: Euclidean theo nhóm",
    "fusion_cosine": "A–F: cosine theo nhóm",
    "fusion_hellinger": "A–F: Hellinger ở B",
    "concat_euclidean": "A–F: Euclidean ghép 324 chiều",
}


def pct(value: float) -> str:
    return f"{100 * value:.2f}%".replace(".", ",")


def render(root: Path, destination: Path) -> None:
    report = json.loads((root / "summary.json").read_text(encoding="utf-8"))
    rows = [json.loads(line) for line in (root / "query_results.jsonl").open(encoding="utf-8")]
    scenarios = report["protocol"]["scenarios"]
    summary = report["summary"]
    if set(scenarios) != set(NAMES) or len(rows) != 599 * 4:
        raise ValueError("unexpected experiment output")
    for row in rows:
        if any(set(hit["group_distances"]) != set("abcdef") for hit in row["top5"]):
            raise ValueError("ranked hit without all six group scores")
    lines = [
        "# Đánh giá bốn cách đo tương đồng bằng đủ sáu vector A–F",
        "",
        "Ngày chạy: 20/11/2026. Đây là kết quả truy hồi từ sáu JSONL đã trích xuất, không phải thời gian trích xuất video hay chạy API/CSDL.",
        "",
        "> Thí nghiệm đối chứng yêu cầu đủ sáu nhóm, không phải quality gate runtime hiện hành.",
        "> Các đường dẫn outputs là artifact cục bộ, không có sẵn khi clone GitHub.",
        "",
        "## Giao thức",
        "",
        "- Ghép đúng 599 video theo đường dẫn từ cả sáu nhóm A(16), B(120), C(24), D(84), E(48), F(32): tổng 324 chiều. Nguồn gồm 25 người và 6 hành động. Mỗi kết quả được xếp hạng **bắt buộc có khoảng cách của cả sáu nhóm**; script kiểm tra điều này cho mọi vị trí Top-5.",
        "- Chia năm lượt theo mã người: mỗi lượt năm người làm query, 20 người còn lại làm gallery (479 hoặc 480 video). Tổng 599 query; mỗi người xuất hiện đúng một lượt. Nhãn chỉ dùng tính metric sau xếp hạng.",
        "- Fit mean/std z-score trên các quan sát hợp lệ trong gallery của từng lượt. Không fit trên query, không dùng số 0 điền thiếu. Bỏ chiều có dưới hai quan sát hoặc std ≤ `1e-8`. Cả 324 chiều đều hoạt động trong từng lượt, nhưng từng video có thể thiếu vài chiều.",
        "- Mỗi nhóm của query và ứng viên phải có ≥25 quan sát, độ phủ ≥50%, ít nhất 50% chiều nhóm hợp lệ; giữa cặp phải có ≥50% chiều hợp lệ chung. Cả **sáu nhóm** đều phải đạt. Support chung ≥70%; thiếu kết quả được tính 0 trong P@5/mAP@5.",
        "- Trọng số A:B:C:D:E:F khi cộng khoảng cách nhóm là `1:1:1:1:0,5:1`. Đây là lựa chọn thiết kế cố định. Kịch bản ghép 324 chiều dùng một RMS Euclidean chung nên số chiều nhiều hơn tự có ảnh hưởng lớn hơn.",
        "",
        "Bốn kịch bản đều dùng A–F: **(1)** RMS Euclidean sau z-score trong từng nhóm rồi trung bình có trọng số; **(2)** `1 − cosine` trong từng nhóm rồi trung bình có trọng số; **(3)** như (1), nhưng B dùng Hellinger trên 96 bin histogram và RMS Euclidean trên 24 chiều cường độ, hai phần chia cho trung vị khoảng cách cặp gallery của lượt rồi chia đều; **(4)** RMS Euclidean trên toàn bộ các chiều hợp lệ chung của vector ghép 324 chiều, với điều kiện từng nhóm đều đạt gate.",
        "",
        "## Kết quả trên toàn bộ 599 query",
        "",
        "| Kịch bản | Trả đủ Top-5 | Top-1 | Hit@5 | Precision@5 | mAP@5 |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for scenario in scenarios:
        m = summary[scenario]["overall"]
        lines.append(f"| {NAMES[scenario]} | {m['served']}/599 | {pct(m['top1'])} | {pct(m['hit_at_5'])} | {pct(m['precision_at_5'])} | {pct(m['map_at_5'])} |")
    lines += [
        "",
        "**Yêu cầu đủ sáu nhóm làm 99 query không được phục vụ**: 41 query thiếu chất lượng ở cả sáu nhóm và 58 query chỉ thiếu D. Hellinger mất thêm hai query vì histogram B thiếu ô. Ba kịch bản còn lại phục vụ 500/599 query; Hellinger phục vụ 498/599. Query không phục vụ nhận 0 điểm ở bảng trên. Tất cả query được phục vụ đều trả đủ năm vị trí.",
        "",
        "Trên cùng **498 query** được phục vụ bởi cả bốn kịch bản, Precision@5 là " + "; ".join(
            f"{NAMES[s]} **{pct(summary['common_served'][s]['precision_at_5'])}**" for s in scenarios
        ) + ". Đây là phép đối chiếu cùng query; bảng toàn bộ phản ánh thêm khả năng phục vụ.",
        "",
        "Chênh lệch P@5 so với Euclidean theo nhóm, dùng bootstrap lấy mẫu lại theo **25 người** (20.000 mẫu, seed `20261120`):",
        "",
        "| Kịch bản | Hiệu P@5 | Khoảng phân vị 95% | Người tăng / giảm |",
        "| --- | ---: | ---: | ---: |",
    ]
    for scenario in scenarios[1:]:
        d = summary["paired_delta_vs_fusion_euclidean"][scenario]
        low, high = d["person_cluster_bootstrap_95_percent_interval"]
        lines.append(f"| {NAMES[scenario]} | {100*d['precision_at_5_difference']:+.2f} điểm | {100*low:+.2f} đến {100*high:+.2f} điểm | {d['better_people']} / {d['worse_people']} |".replace(".", ","))
    lines += [
        "",
        "Khoảng này chỉ đo độ biến thiên theo người trong bộ KTH hiện có. Bộ trích xuất A–F trước đây đã được xem/điều chỉnh trên cùng dataset, nên đây chưa phải kiểm chứng ngoại bộ hoàn toàn chưa chạm dữ liệu.",
        "",
        "## Đủ sáu loại vận động",
        "",
        "Precision@5 tính cả query bị từ chối là 0; số query mỗi lớp có trong bảng. Các lớp jogging/running vẫn khó phân biệt khi đòi đủ sáu nhóm.",
        "",
        "| Hành động | Query | Phục vụ Euclidean | Phục vụ Hellinger | Euclidean nhóm | Cosine nhóm | Hellinger ở B | Euclidean 324 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for action, m in summary[scenarios[0]]["by_action"].items():
        values = [pct(summary[s]["by_action"][action]["precision_at_5"]) for s in scenarios]
        lines.append(f"| {action} | {m['queries']} | {m['served']} | {summary['fusion_hellinger']['by_action'][action]['served']} | " + " | ".join(values) + " |")
    lines += [
        "",
        "Cosine có P@5 cao hơn trên running nhưng thấp hơn trên jogging và walking. Euclidean theo nhóm có mAP@5 tổng cao nhất; cosine nhỉnh hơn 0,07 điểm P@5 tổng. Khoảng bootstrap của hiệu này bao gồm 0, nên chưa có căn cứ mạnh để khẳng định một trong hai hơn về P@5 tổng.",
        "",
        "## Đủ 25 người",
        "",
        "Mỗi người có 24 clip, riêng person13 có 23. `Phục vụ` là số query của Euclidean theo nhóm; Hellinger có thể thấp hơn hai query. P@5 trong bảng vẫn tính các query không phục vụ là 0.",
        "",
        "| Người | Query | Phục vụ | Euclidean nhóm | Cosine nhóm | Hellinger ở B | Euclidean 324 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for person, m in summary[scenarios[0]]["by_person"].items():
        values = [pct(summary[s]["by_person"][person]["precision_at_5"]) for s in scenarios]
        lines.append(f"| {person} | {m['queries']} | {m['served']} | " + " | ".join(values) + " |")
    lines += [
        "",
        "Người 14 (9/24 query được phục vụ ở ba kịch bản) và 16 (10/24) có độ phủ thấp nhất. `person22_handwaving_d2.mp4` chỉ có 7/174 cặp B hợp lệ (4,02%); vector điền 0 của clip đó không được hiểu thành chuyển động bằng 0. Từ chối query ít dữ liệu làm P@5 toàn bộ giảm, nhưng tránh xếp hạng bằng tín hiệu thiếu.",
        "",
        "## Năm lượt chia người",
        "",
        "| Lượt | Người làm query | Gallery | Query | Phục vụ Euclidean | Phục vụ Hellinger | P@5 Euclidean nhóm | P@5 cosine | P@5 Hellinger | P@5 Euclidean 324 |",
        "| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    profiles = json.loads((root / "fold_profiles.json").read_text(encoding="utf-8"))
    for fold in profiles:
        index = str(fold["fold"])
        metrics = [summary[s]["by_fold"][index] for s in scenarios]
        people = ", ".join(f"{person:02d}" for person in fold["test_people"])
        lines.append(f"| {index} | {people} | {fold['train_videos']} | {fold['test_videos']} | {metrics[0]['served']} | {metrics[2]['served']} | " + " | ".join(pct(m["precision_at_5"]) for m in metrics) + " |")
    lines += [
        "",
        "## Kết quả trung gian và log",
        "",
        "- `outputs/evaluation/similarity-scenarios/summary.json`: giao thức, SHA-256 của sáu JSONL, kết quả tổng/theo lượt/theo người/theo hành động, ma trận nhầm Top-1, nguyên nhân từ chối và khoảng bootstrap.",
        "- `outputs/evaluation/similarity-scenarios/fold_profiles.json`: mean/std, số phép đo hợp lệ, các chiều hoạt động, số video dùng được của từng nhóm trong mỗi lượt và trung vị hiệu chỉnh Hellinger. Đây là 5 profile riêng, mỗi profile có đủ A–F.",
        "- `outputs/evaluation/similarity-scenarios/query_results.jsonl`: 2.396 dòng = 599 query × 4 kịch bản. Mỗi dòng có quality của cả sáu nhóm, số ứng viên đủ điều kiện, Top-5, support, khoảng cách A–F, tỷ lệ chiều hợp lệ chung và hai khoảng cách thành phần của B trong kịch bản Hellinger.",
        "",
    ]
    sample = next(row for row in rows if row["scenario"] == "fusion_euclidean" and
                  row["path"] == "data/raw/handclapping/person01_handclapping_d1.mp4")
    hit = sample["top5"][0]
    component_text = "; ".join(f"{g.upper()} {hit['group_distances'][g]:.3f}" for g in "abcdef")
    lines += [
        f"Ví dụ `person01_handclapping_d1.mp4`: Euclidean theo nhóm xếp một clip handclapping của person{hit['person']:02d} đầu tiên, điểm tổng {hit['distance']:.3f}, support {hit['support']:.2f}. Sáu khoảng cách thành phần: {component_text}. Điểm tổng tính theo trọng số đã nêu, và mỗi thành phần đều có trong log. Giá trị distance giữa các công thức khác nhau có thang khác nhau; so thứ hạng và metric khi đánh giá.",
        "",
        "Cả sáu **nhóm vector** tham gia mọi kết quả được trả. Một số chiều riêng lẻ vẫn có thể thiếu và được loại theo validity mask; log ghi tỷ lệ chiều chung của từng nhóm. Nếu yêu cầu mọi vị trí trong đủ 324 chiều đều hợp lệ, cần một giao thức chặt hơn nữa và tỷ lệ phục vụ sẽ thấp hơn.",
        "",
        "## Diễn giải",
        "",
        "Khi bắt buộc đủ sáu nhóm, cosine và Euclidean theo nhóm gần nhau về P@5 tổng. Euclidean theo nhóm có mAP@5 cao nhất; cách ghép 324 chiều rồi đo Euclidean thấp hơn, phù hợp nhận xét số chiều của B/D có thể chi phối khi không cân bằng nhóm. Hellinger ở B không cho lợi ích rõ trong cấu hình hiện tại và đòi histogram đầy đủ hơn.",
        "",
        "Giới hạn lớn nhất là độ phủ: 99/599 query không đủ cả sáu nhóm, trong đó 58 chỉ thiếu D. KTH gồm 599 clip ngắn, sáu hành động, camera tương đối tĩnh; kết quả không chứng minh hiệu quả trên video tự nhiên hoặc truy vấn ngoài sáu lớp. Trọng số, ngưỡng và hiệu chỉnh Hellinger chưa được tối ưu trên tập phát triển độc lập.",
        "",
        "Chạy lại từ thư mục gốc:",
        "",
        "```powershell",
        "python scripts/evaluate_similarity_scenarios.py",
        "python scripts/render_similarity_report.py",
        "python -m unittest discover -s tests -p test_similarity_scenarios.py -v",
        "```",
        "",
        "Sáu kiểm thử cho mask B/D, Euclidean/cosine, chiều thiếu, fit trên gallery và bắt buộc sáu nhóm đều đạt. Script còn tự kiểm tra đủ 599 video, 25 người, sáu hành động, đủ 2.396 kết quả, không rò người query vào Top-5 và mọi hit có sáu khoảng cách thành phần. Các file dưới `outputs/` bị Git bỏ qua; cần lưu chúng cùng báo cáo để truy vết chi tiết.",
        "",
    ]
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("outputs/evaluation/similarity-scenarios"))
    parser.add_argument("--output", type=Path, default=Path("outputs/evaluation/similarity-scenarios/report.md"))
    arguments = parser.parse_args()
    render(arguments.input, arguments.output)
    print(arguments.output)


if __name__ == "__main__":
    main()
