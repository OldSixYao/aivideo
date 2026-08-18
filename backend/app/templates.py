from dataclasses import dataclass


@dataclass(frozen=True)
class PromptTemplate:
    key: str
    version: str
    body: str

    def render(self, **values: str) -> str:
        return self.body.format(**values)


IMAGE_TEMPLATE_V1 = PromptTemplate(
    key="image.model-worn",
    version="image.v1",
    body=(
        "Create a realistic vertical fashion product image using the uploaded garment "
        "as the only garment reference. Show one adult model wearing the exact garment. "
        "Keep the visible front silhouette, color, neckline, sleeves, hem, fabric appearance, "
        "prints, seams, buttons, zippers, and logo placement unchanged. "
        "Do not redesign the garment, add details, invent a back view, or add text. "
        "Keep the front clearly visible and avoid large occlusions. "
        "Vertical 9:16, natural TikTok fashion UGC style."
    ),
)

VIDEO_TEMPLATE_V1 = PromptTemplate(
    key="video.product-shot",
    version="video.v1",
    body=(
        "Use the reference image as the visual source of truth. Keep the person's identity "
        "and the garment's visible front design unchanged. Use subtle natural movement and "
        "smooth camera motion. Do not turn the model around, reveal an invented back design, "
        "alter the garment, add text, change colors, or cover the main product area. "
        "Vertical 9:16 fashion product video."
    ),
)

STORYBOARD_TEMPLATE_V1 = PromptTemplate(
    key="storyboard.three-shot",
    version="storyboard.v1",
    body="Three vertical shots using only these verified selling points: {selling_points}.",
)

TEMPLATES = {template.key: template for template in (IMAGE_TEMPLATE_V1, VIDEO_TEMPLATE_V1, STORYBOARD_TEMPLATE_V1)}


def get_template(key: str, version: str | None = None) -> PromptTemplate:
    template = TEMPLATES[key]
    if version is not None and template.version != version:
        raise KeyError(f"template {key} does not have version {version}")
    return template

