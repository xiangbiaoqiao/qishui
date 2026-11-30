import sys, cv2
from rapidocr_onnxruntime import RapidOCR
img = cv2.imread(sys.argv[1])
h, w = img.shape[:2]
print(f"[原图] {w}x{h}")
scale = 720.0 / w
small = cv2.resize(img, (720, int(h * scale)))
engine = RapidOCR()
res, _ = engine(small)
if not res:
    print("OCR 无结果")
    sys.exit()
for box, text, score in res:
    xs = [p[0] for p in box]; ys = [p[1] for p in box]
    cx = (min(xs) + max(xs)) / 2 / scale
    cy = (min(ys) + max(ys)) / 2 / scale
    print(f"{text}\t{float(score):.2f}\t({cx:.0f},{cy:.0f})")
