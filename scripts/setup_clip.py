"""Optional local image search model. Run from the project directory."""
from setup_embed import setup, OUT
if __name__ == '__main__':
    setup("Xenova/clip-vit-base-patch32", OUT.parent / "clip", "6b7c523703ae26e39be4b03774966f8571c7f523", {
        "onnx/vision_model_quantized.onnx": (89117001, "583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299"),
        "onnx/text_model_quantized.onnx": (64504507, "73baab855d406190da9faa498cfedf65f15cf309f4cc7385b7b032e6d08e5c3a"),
        "tokenizer.json": (2224119, "bc1f77d20440541dd073ebae6f6c401087c7d34e")
    })
