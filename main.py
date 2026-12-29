import base64
import io
import math
import random
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from PIL import Image, ImageColor, ImageDraw, ImageFilter
from pydantic import BaseModel

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")

# ブラウザから受け取るパラメータの定義
class SplatterParams(BaseModel):
    size: int = 800
    core_radius: int = 150
    num_spikes: int = 12
    spike_length_min: float = 1.4
    spike_length_max: float = 2.2
    spacing_jitter: float = 0.5
    connection_prob_base: float = 1.0
    blur_radius: int = 21
    threshold: int = 100
    num_images: int = 6
    ink_color_code: str = "#ffffff"


def create_ink_splatter(p: SplatterParams) -> Image.Image:
    # 最小・最大が逆転して入力された場合の安全対策
    len_min = min(p.spike_length_min, p.spike_length_max)
    len_max = max(p.spike_length_min, p.spike_length_max)

    ink_color = ImageColor.getrgb(p.ink_color_code)
    canvas = Image.new("L", (p.size, p.size), 0)
    draw = ImageDraw.Draw(canvas)
    center = (p.size // 2, p.size // 2)

    # 1. 中央の核
    draw.ellipse(
        [
            center[0] - p.core_radius,
            center[1] - p.core_radius,
            center[0] + p.core_radius,
            center[1] + p.core_radius,
        ],
        fill=255,
    )

    if p.num_spikes > 0:
        angle_step = (2 * math.pi) / p.num_spikes

        # 2. 飛沫の生成
        for i in range(p.num_spikes):
            base_angle = i * angle_step
            jitter = random.uniform(-0.5, 0.5) * angle_step * p.spacing_jitter
            angle = base_angle + jitter

            length = p.core_radius * random.uniform(len_min, len_max)

            tip_x = center[0] + length * math.cos(angle)
            tip_y = center[1] + length * math.sin(angle)

            if p.connection_prob_base >= 1.0:
                is_connected = True
            else:
                denom = p.core_radius * len_max
                dist_factor = 1.0 - (length / denom) * 0.3 if denom > 0 else 1.0
                is_connected = random.random() < (p.connection_prob_base * dist_factor)

            if is_connected:
                rand_width_scale = random.uniform(0.6, 1.3)
                spike_points = []
                steps = 12
                for s in range(steps + 1):
                    t = s / steps
                    if t < 0.8:
                        width = (18 * (1 - t) + 6) * rand_width_scale
                    else:
                        width = (12 + 10 * (t - 0.8) * 5) * random.uniform(0.9, 1.2)
                    curr_dist = length * t
                    cx = center[0] + curr_dist * math.cos(angle)
                    cy = center[1] + curr_dist * math.sin(angle)
                    perp_angle = angle + math.pi / 2
                    spike_points.append(
                        (
                            cx + width * math.cos(perp_angle),
                            cy + width * math.sin(perp_angle),
                        )
                    )

                for s in range(steps, -1, -1):
                    t = s / steps
                    if t < 0.8:
                        width = (18 * (1 - t) + 6) * rand_width_scale
                    else:
                        width = (12 + 10 * (t - 0.8) * 5) * random.uniform(0.9, 1.2)
                    curr_dist = length * t
                    cx = center[0] + curr_dist * math.cos(angle)
                    cy = center[1] + curr_dist * math.sin(angle)
                    perp_angle = angle - math.pi / 2
                    spike_points.append(
                        (
                            cx + width * math.cos(perp_angle),
                            cy + width * math.sin(perp_angle),
                        )
                    )

                draw.polygon(spike_points, fill=255)
            else:
                tip_r_w = random.uniform(8, 20)
                tip_r_h = tip_r_w * random.uniform(1.1, 1.4)
                draw.ellipse(
                    [tip_x - tip_r_w, tip_y - tip_r_h, tip_x + tip_r_w, tip_y + tip_r_h],
                    fill=255,
                )

    # 3. 仕上げ（メタボール処理）
    if p.blur_radius > 0:
        canvas = canvas.filter(ImageFilter.GaussianBlur(radius=p.blur_radius))
    canvas = canvas.point(lambda x: 255 if x > p.threshold else 0)

    # 4. 色の適用（背景透過RGBA）
    result = Image.new("RGBA", (p.size, p.size), (0, 0, 0, 0))
    color_layer = Image.new("RGBA", (p.size, p.size), ink_color + (255,))
    result.paste(color_layer, (0, 0), mask=canvas)

    return result


@app.get("/", response_class=HTMLResponse)
def read_root():
    with open("index.html", "r", encoding="utf-8") as f:
        return f.read()


@app.post("/generate")
def generate_images(params: SplatterParams):
    images_b64 = []
    # サーバー負荷を防ぐため、一度に生成する上限を20枚に制限
    count = min(max(params.num_images, 1), 20)

    for _ in range(count):
        img = create_ink_splatter(params)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        b64_str = base64.b64encode(buf.getvalue()).decode("utf-8")
        images_b64.append(f"data:image/png;base64,{b64_str}")

    return {"images": images_b64}
