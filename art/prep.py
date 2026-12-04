#!/usr/bin/env python3
"""스마트킥 v44 러닝 모드용 이미지 준비.

images CLI 로 만든 원본(흰 배경)을 게임에서 바로 쓸 수 있게 다듬습니다.
 - 캐릭터·결승선: 테두리에서 이어진 흰 배경만 투명하게 (눈·신발 안쪽 흰색은 유지)
 - 배경·트랙: 가로로 길게 리사이즈한 JPEG
결과는 smart-kicker/art/ 아래에 저장합니다.
"""
import os
from collections import deque

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    return Image.open(os.path.join(HERE, name)).convert("RGB")


def cutout(im, tol=242, feather=3):
    """가장자리와 이어진 흰색만 지웁니다 (안쪽 흰색 보존)."""
    a = np.asarray(im).astype(np.int16)
    h, w, _ = a.shape
    near_white = (a[:, :, 0] >= tol) & (a[:, :, 1] >= tol) & (a[:, :, 2] >= tol)
    outside = np.zeros((h, w), dtype=bool)
    dq = deque()
    for x in range(w):
        for y in (0, h - 1):
            if near_white[y, x] and not outside[y, x]:
                outside[y, x] = True
                dq.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if near_white[y, x] and not outside[y, x]:
                outside[y, x] = True
                dq.append((y, x))
    while dq:
        y, x = dq.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and near_white[ny, nx] and not outside[ny, nx]:
                outside[ny, nx] = True
                dq.append((ny, nx))
    alpha = np.where(outside, 0, 255).astype(np.uint8)
    # 살짝 부드럽게 (계단 현상 완화)
    if feather > 0:
        al = alpha.astype(np.float32)
        for _ in range(feather):
            pad = np.pad(al, 1, mode="edge")
            al = (pad[1:-1, 1:-1] * 4 + pad[:-2, 1:-1] + pad[2:, 1:-1] + pad[1:-1, :-2] + pad[1:-1, 2:]) / 8.0
        al = np.maximum(al, alpha.astype(np.float32))
        alpha = al.astype(np.uint8)
    out = np.dstack([np.asarray(im).astype(np.uint8), alpha])
    img = Image.fromarray(out, "RGBA")
    bbox = img.getchannel("A").point(lambda v: 255 if v > 12 else 0).getbbox()
    if bbox:
        pad = 6
        img = img.crop((max(0, bbox[0] - pad), max(0, bbox[1] - pad),
                        min(img.width, bbox[2] + pad), min(img.height, bbox[3] + pad)))
    return img


def fit_height(img, target_h):
    w = max(1, int(round(img.width * target_h / float(img.height))))
    return img.resize((w, target_h), Image.LANCZOS)


def save_png(img, name):
    path = os.path.join(HERE, name)
    img.save(path, optimize=True)
    print(name, img.size, os.path.getsize(path) // 1024, "KB")


def save_jpg(img, name, q=84):
    path = os.path.join(HERE, name)
    img.convert("RGB").save(path, quality=q, optimize=True, progressive=True)
    print(name, img.size, os.path.getsize(path) // 1024, "KB")


def mirror_wide(img, name, q=84):
    """가로로 이어 붙여도 이음매가 보이지 않게 [원본][좌우반전]으로 붙입니다.
    맞닿는 두 변이 같은 픽셀이라 repeat-x 로 돌려도 경계가 티나지 않습니다."""
    wide = Image.new("RGB", (img.width * 2, img.height))
    wide.paste(img, (0, 0))
    wide.paste(img.transpose(Image.FLIP_LEFT_RIGHT), (img.width, 0))
    save_jpg(wide, name, q)


def main():
    # 배경 (파노라마) — 1600px 로
    bg = load("raw-bg.png")
    bg = bg.resize((1600, int(round(1600 * bg.height / float(bg.width)))), Image.LANCZOS)
    save_jpg(bg, "run-bg.jpg", 86)
    print("bg aspect", bg.width / float(bg.height))
    mirror_wide(bg, "run-bg-wide.jpg", 84)

    # 트랙 (가로 스트립)
    gr = load("raw-ground.png")
    # 위·아래 초록 여백은 남기되 전체 비율 유지
    gr = gr.resize((1200, int(round(1200 * gr.height / float(gr.width)))), Image.LANCZOS)
    save_jpg(gr, "run-ground.jpg", 86)
    print("ground aspect", gr.width / float(gr.height))
    mirror_wide(gr, "run-ground-wide.jpg", 86)

    # 결승선 아치
    fin = cutout(load("raw-finish.png"))
    fin = fit_height(fin, 380)
    save_png(fin, "run-finish.png")
    print("finish aspect", fin.width / float(fin.height))

    # 캐릭터 4장 (달리기·발차기 × 홍·청) — 같은 키 높이로
    for name, out in (("raw-red-run.png", "run-red.png"), ("raw-blue-run.png", "run-blue.png"),
                      ("raw-red-kick.png", "run-red-kick.png"), ("raw-blue-kick.png", "run-blue-kick.png")):
        ch = fit_height(cutout(load(name)), 400 if "kick" not in name else 420)
        save_png(ch, out)
        print("  ", out, "aspect", round(ch.width / float(ch.height), 3))


if __name__ == "__main__":
    main()
