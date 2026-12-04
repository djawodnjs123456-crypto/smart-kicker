#!/usr/bin/env python3
"""스마트킥 v45 러닝 모드 — 달리기 2번째 스트라이드(run-*-2.png) 준비.

images CLI 로 만든 "다리 모은 패싱 포즈"(흰 배경)를 기존 run-red.png / run-blue.png
와 번갈아 그려도 튀지 않게 다듬습니다.

 - 테두리에서 이어진 흰 배경만 투명하게 (prep.py 의 cutout 과 같은 방식)
 - 얼굴(살색 덩어리) + 머리카락 크기로 두 프레임의 캐릭터 크기를 같게 맞춤
 - 머리카락 중심 x 를 기준 프레임과 맞추고(좌우로 튀지 않게),
   발바닥(알파 bbox 아래)을 캔버스 아래에 붙임 → 게임의 bottom 정렬 그대로
   다리를 모은 프레임에서 몸이 살짝 떠오르는 자연스러운 바운스가 생깁니다.
결과: art/run-red-2.png, art/run-blue-2.png
"""
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(os.path.dirname(HERE))

sys.path.insert(0, HERE)
from prep import cutout  # 같은 투명 처리 사용


def bbox_of_alpha(img, thr=12):
    return img.getchannel("A").point(lambda v: 255 if v > thr else 0).getbbox()


def _comps(mask, step=2):
    """연결 요소(2픽셀 다운샘플) — 살색 덩어리 찾기용."""
    m = mask[::step, ::step]
    h, w = m.shape
    seen = np.zeros_like(m, bool)
    out = []
    for y in range(h):
        for x in range(w):
            if not m[y, x] or seen[y, x]:
                continue
            stack = [(y, x)]
            seen[y, x] = True
            ys = []
            xs = []
            while stack:
                cy, cx = stack.pop()
                ys.append(cy)
                xs.append(cx)
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < h and 0 <= nx < w and m[ny, nx] and not seen[ny, nx]:
                            seen[ny, nx] = True
                            stack.append((ny, nx))
            out.append((len(ys), min(xs) * step, min(ys) * step,
                        (max(xs) + 1) * step, (max(ys) + 1) * step))
    out.sort(reverse=True)
    return out


def head_box(img):
    """얼굴(위쪽에서 가장 큰 살색 덩어리) + 그 위 머리카락 영역."""
    a = np.asarray(img)
    al = a[:, :, 3] > 60
    r = a[:, :, 0].astype(int)
    g = a[:, :, 1].astype(int)
    b = a[:, :, 2].astype(int)
    skin = al & (r > 225) & (g > 165) & (g < 235) & (b > 100) & (b < 200)
    dark = al & (r < 80) & (g < 80) & (b < 80)
    faces = [c for c in _comps(skin) if c[0] > 200]
    if not faces:
        return None
    face = min(faces, key=lambda c: c[2])
    fx0, fy0, fx1, fy1 = face[1], face[2], face[3], face[4]
    fh = max(1, fy1 - fy0)
    fw = max(1, fx1 - fx0)
    y_top = max(0, fy0 - int(fh * 1.6))
    y_bot = fy0 + int(fh * 0.55)
    x0 = max(0, fx0 - int(fw * 0.6))
    x1 = fx1 + int(fw * 0.6)
    sub = dark[y_top:y_bot, x0:x1]
    ys, xs = np.nonzero(sub)
    if not len(xs):
        return None
    return dict(face_h=fh, face_w=fw,
                hair=(x0 + xs.min(), y_top + ys.min(), x0 + xs.max() + 1, y_top + ys.max() + 1))


def scale_to_ref(ref, img):
    rh = head_box(ref)
    nh = head_box(img)
    if not rh or not nh:
        return img, 1.0
    hw_r = rh["hair"][2] - rh["hair"][0]
    hh_r = rh["hair"][3] - rh["hair"][1]
    hw_n = nh["hair"][2] - nh["hair"][0]
    hh_n = nh["hair"][3] - nh["hair"][1]
    f = ((hw_r / float(hw_n)) + (hh_r / float(hh_n))) / 2.0
    w = max(1, int(round(img.width * f)))
    h = max(1, int(round(img.height * f)))
    return img.resize((w, h), Image.LANCZOS), f


def place(ref, img):
    """기준 프레임과 같은 비율의 캔버스에 올립니다.

    게임은 img 를 height:100% 로 그리므로, 캔버스 높이 대비 위치가 화면 위치를 정합니다.
    → 머리카락 중심 x / 캔버스 높이, 발바닥 / 캔버스 높이 를 기준 프레임과 똑같이 맞춥니다.
    """
    rb = bbox_of_alpha(ref)
    rh = head_box(ref)
    nb = bbox_of_alpha(img)
    nh = head_box(img)
    if not (rb and rh and nb and nh):
        return img
    fig_h = nb[3] - nb[1]
    # 기준: 캔버스 400 중 그림 396, 발바닥 아래 2px
    fig_ratio = (rb[3] - rb[1]) / float(ref.height)
    H = int(round(fig_h / fig_ratio))
    W = int(round(H * ref.width / float(ref.height)))
    head_cx = H * ((rh["hair"][0] + rh["hair"][2]) / 2.0) / ref.height
    pad_b = H - fig_h - int(round(H * (ref.height - rb[3]) / float(ref.height)))
    head_cx_n = (nh["hair"][0] + nh["hair"][2]) / 2.0
    dx = int(round(head_cx - head_cx_n))
    dy = pad_b - nb[1]
    # 캐릭터가 캔버스를 넘치면(좌우) 캔버스를 넓혀 잘리지 않게
    left = min(0, dx)
    right = max(W, dx + img.width)
    if left or right != W:
        W, dx = right - left, dx - left
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    canvas.alpha_composite(img, (dx, dy))
    return canvas


def main():
    jobs = [
        ("run-red.png", os.path.join(WS, "downloads/raw-red-run2e.png"), "run-red-2.png"),
        ("run-blue.png", os.path.join(WS, "downloads/raw-blue-run2e.png"), "run-blue-2.png"),
    ]
    for ref_name, raw, out in jobs:
        ref = Image.open(os.path.join(HERE, ref_name)).convert("RGBA")
        new = cutout(Image.open(raw).convert("RGB"))
        new, f = scale_to_ref(ref, new)
        new = place(ref, new)
        path = os.path.join(HERE, out)
        new.save(path, optimize=True)
        rh = head_box(ref)
        nh = head_box(new)
        rb = bbox_of_alpha(ref)
        nb = bbox_of_alpha(new)
        print(out, new.size, os.path.getsize(path) // 1024, "KB", "scale %.3f" % f,
              "| ref head w/h %d/%d" % (rh["hair"][2] - rh["hair"][0], rh["hair"][3] - rh["hair"][1]),
              "new head w/h %d/%d" % (nh["hair"][2] - nh["hair"][0], nh["hair"][3] - nh["hair"][1]),
              "| head top above feet ref %d new %d" % (rb[3] - rh["hair"][1], nb[3] - nh["hair"][1]),
              "| head cx ref %d new %d" % ((rh["hair"][0] + rh["hair"][2]) // 2, (nh["hair"][0] + nh["hair"][2]) // 2))


if __name__ == "__main__":
    main()
