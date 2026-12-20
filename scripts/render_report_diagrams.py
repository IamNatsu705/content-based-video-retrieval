"""Render report diagrams and the current-catalog search latency chart."""

import json
from pathlib import Path

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch


DEST = Path('docs/00-source-documents/report-assets/section-3-4')
INK = '#20334a'
BLUE = '#e7f0fa'
TEAL = '#e4f4f0'
GOLD = '#fff1d8'
LINE = '#58728d'

plt.rcParams.update({
    'font.family': 'Arial',
    'font.size': 10,
    'svg.fonttype': 'path',
})


def canvas(width, height):
    fig, ax = plt.subplots(figsize=(width, height))
    fig.patch.set_facecolor('white')
    ax.set_xlim(0, width)
    ax.set_ylim(0, height)
    ax.set_aspect('equal')
    ax.axis('off')
    fig.subplots_adjust(0, 0, 1, 1)
    return fig, ax


def box(ax, x, y, width, height, title, subtitle='', fill=BLUE):
    patch = FancyBboxPatch(
        (x - width / 2, y - height / 2), width, height,
        boxstyle='round,pad=0.08,rounding_size=0.13',
        linewidth=1.4, edgecolor=LINE, facecolor=fill,
    )
    ax.add_patch(patch)
    ax.text(x, y + (0.12 if subtitle else 0), title, ha='center', va='center',
            color=INK, fontsize=10.5, fontweight='bold')
    if subtitle:
        ax.text(x, y - 0.25, subtitle, ha='center', va='center',
                color=INK, fontsize=8.3)


def arrow(ax, start, end, *, bend=0, dashed=False):
    patch = FancyArrowPatch(
        start, end, arrowstyle='-|>', mutation_scale=14,
        connectionstyle=f'arc3,rad={bend}', linewidth=1.5,
        linestyle='--' if dashed else '-', color=LINE,
    )
    ax.add_patch(patch)


def save(fig, name):
    DEST.mkdir(parents=True, exist_ok=True)
    fig.savefig(DEST / f'{name}.svg', transparent=False)
    fig.savefig(DEST / f'{name}.png', dpi=250, transparent=False)
    plt.close(fig)


def pipeline():
    fig, ax = canvas(18.2, 4.9)
    ax.text(0.45, 4.55, 'XÂY DỰNG KHO', color=LINE, fontsize=9.5, fontweight='bold')
    ax.text(0.45, 2.52, 'TRUY VẤN', color=LINE, fontsize=9.5, fontweight='bold')

    top_y, bottom_y = 3.62, 1.42
    top = [
        (1.15, 1.8, 'Video kho', ''),
        (3.60, 2.4, 'Giải mã và', 'trích đặc trưng A–F'),
        (6.35, 2.3, 'Kiểm tra đủ', 'sáu nhóm'),
        (9.00, 2.0, 'PostgreSQL', 'vector gốc và cờ hợp lệ'),
    ]
    for x, width, title, subtitle in top:
        box(ax, x, top_y, width, .84, title, subtitle, TEAL)
    for (x1, w1, *_), (x2, w2, *_) in zip(top, top[1:]):
        arrow(ax, (x1 + w1 / 2 + .08, top_y), (x2 - w2 / 2 - .08, top_y))

    bottom = [
        (1.22, 2.0, 'MP4 mới hoặc', 'mã video trong kho'),
        (3.63, 2.05, 'Chuẩn hóa / đọc', '25 Hz → A–F / vector kho'),
        (6.13, 2.15, 'Kiểm tra', 'chất lượng'),
        (8.83, 2.0, 'Sáu chỉ mục', 'HNSW'),
        (11.25, 1.82, 'Hợp ID,', 'loại trùng'),
        (13.93, 2.53, 'Chấm lại', 'vector gốc và cờ hợp lệ'),
        (16.84, 2.05, 'Top 5 đạt', 'ngưỡng hỗ trợ'),
    ]
    for x, width, title, subtitle in bottom:
        box(ax, x, bottom_y, width, .88, title, subtitle,
            GOLD if x in (8.83, 16.84) else BLUE)
    for (x1, w1, *_), (x2, w2, *_) in zip(bottom, bottom[1:]):
        arrow(ax, (x1 + w1 / 2 + .08, bottom_y),
              (x2 - w2 / 2 - .08, bottom_y))
    arrow(ax, (9.0, top_y - .5), (8.83, bottom_y + .53))
    arrow(ax, (10.13, top_y + .25), (13.93, bottom_y + .53), bend=-.48,
          dashed=True)
    ax.text(12.05, 4.13, 'nạp vector gốc vào RAM khi khởi tạo', ha='center', color=LINE, fontsize=8.6)
    arrow(ax, (6.13, .9), (6.13, .48))
    ax.text(6.13, .25, 'Không đủ: insufficient_features', ha='center', color=LINE, fontsize=8.5)
    save(fig, 'pipeline-hnsw')


def database_links():
    fig, ax = canvas(16.0, 5.6)
    ax.text(.55, 5.18, 'PHIÊN BẢN KHO VÀ DỮ LIỆU DẪN XUẤT',
            color=LINE, fontsize=10, fontweight='bold')
    box(ax, 1.8, 3.6, 2.4, .9, 'catalogs', 'phiên bản kho', TEAL)
    box(ax, 5.0, 3.6, 2.3, .9, 'videos', 'danh mục video', TEAL)
    box(ax, 8.3, 3.6, 2.75, .9, 'feature_groups', 'sáu nhóm vector gốc', BLUE)
    box(ax, 12.25, 3.6, 3.2, .9, 'search_group_vectors', 'vector dẫn xuất', GOLD)
    box(ax, 12.25, 1.85, 3.2, .9, 'Sáu chỉ mục HNSW', 'A–F; khoảng cách L2', GOLD)
    box(ax, 5.0, 1.85, 2.8, .9, 'active_catalog', 'kho đang phục vụ', BLUE)
    box(ax, 1.8, 1.85, 3.2, .9, 'search_runtime_config', 'M, ef_search và số đo', BLUE)
    box(ax, 5.0, .48, 2.9, .7, 'schema_migrations', 'phiên bản lược đồ', '#f1f2f4')
    arrow(ax, (3.08, 3.6), (3.75, 3.6))
    arrow(ax, (6.25, 3.6), (6.83, 3.6))
    arrow(ax, (9.75, 3.6), (10.55, 3.6))
    arrow(ax, (12.25, 3.08), (12.25, 2.38))
    arrow(ax, (1.8, 3.08), (1.8, 2.38))
    arrow(ax, (2.86, 3.08), (5.0, 2.38))
    ax.text(10.2, 4.15, 'dẫn xuất', color=LINE, fontsize=8.7)
    ax.text(12.55, .7, 'Sơ đồ thể hiện liên kết và nguồn dữ liệu; khóa được mô tả ở Bảng 4.4.',
            ha='center', color=LINE, fontsize=8.5)
    save(fig, 'database-links')


def search_latency():
    """Plot the same p95 values reported in Table 5.10."""
    source = Path('outputs/evaluation/hybrid-search-calibration.json')
    calibration = json.loads(source.read_text(encoding='utf-8'))
    if calibration['current_candidate_limit'] != 50 or calibration['current_ef_search'] != 200:
        raise ValueError('The report chart requires M=50 and ef_search=200')
    trial = calibration['trials'][0]
    values = [trial['exact']['p95_ms'], trial['hybrid']['p95_ms']]
    fig, ax = plt.subplots(figsize=(7.2, 3.5))
    bars = ax.bar(['Tìm kiếm chính xác', 'HNSW + xếp hạng lại'], values,
                  color=['#285396', '#65a8ba'], width=.55)
    ax.set_ylabel('Thời gian p95 (ms)')
    ax.set_ylim(0, max(values) * 1.18)
    ax.grid(axis='y', color='#e5e9ed')
    ax.set_axisbelow(True)
    for bar, value in zip(bars, values):
        ax.annotate(f'{value:.3f}'.replace('.', ','),
                    (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                    xytext=(0, 5), textcoords='offset points', ha='center')
    ax.text(.5, -.25, '599 truy vấn · M=50 · ef_search=200 · sau khi có vector truy vấn',
            transform=ax.transAxes, ha='center', color=LINE, fontsize=8.5)
    fig.tight_layout()
    DEST.mkdir(parents=True, exist_ok=True)
    fig.savefig(DEST / 'exact-vs-hnsw-p95.png', dpi=220, bbox_inches='tight')
    plt.close(fig)


if __name__ == '__main__':
    pipeline()
    database_links()
    search_latency()
