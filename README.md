# 娄底寻味 · 个性化美食地图

输入口味、地区和人均预算，生成候选食单并在地图上规划同区路线。这里提供课程项目的公开演示版，包含推荐源码、图文匹配、交互地图及小型对照实验。

## 离线体验

在 GitHub 仓库选择 **Code → Download ZIP**，解压后双击 **demo.html**。输入“米粉”，地区选择“甲街区”，人均上限设为 20 元，查看食单，点击“寻味路线”。地图使用预计算的中文标签向量，可以断网运行。

**数据范围**　example.json 中的 5 个街区、15 家店、菜单、地址、价格与坐标均为虚构，仅演示程序逻辑。真实门店数据、核验人信息、网页截图及课程报告不在此仓库中。示例路线不可用于出行。项目使用 AI 辅助编写和测试。

## 本地模型演示

Windows x64，Python 3.14。首次下载模型约 700 MB。在本目录执行以下命令。

```powershell
python -m pip install -r requirements.txt
python scripts/setup_embed.py
python scripts/setup_llm.py
python scripts/setup_clip.py
python build.py
python app.py
```

程序启动后在本机浏览器打开页面。用“以图找菜”上传一张自己的食物照片，确认 CLIP 提议的类别后查询。关闭本地服务可按 Ctrl+C。

## 主要文件

- `src/engine.py` 按预算、地区和启用状态筛选，对 BGE 向量做归一化，组合语义、片段、标签和预算余量。在线运行本机服务时各项权重依次为 80%、16%、2%、2%。离线演示使用预计算标签和 45%、30%、10%、15% 的权重。
- `src/local_llm.py` 通过 llama.cpp 运行 Qwen2.5，提取偏好。门店信息来自数据表。无检索问答函数仅用于分析错误。
- `src/vision.py` 用 CLIP 在一组固定的食物描述中选择近似类别。
- `web/` 包含交互地图模板、样式与路线计算逻辑。每条路线最多 3 站，显示的是示意距离。
- `evaluate.py` 用 8 条虚构查询比较 6 种排序，标签固定以便复查。安装依赖并下载 BGE 后运行 `python evaluate.py`。测试不代表真实门店或顾客满意度。

## 模型来源

[Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF)、[llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b6672)、[BGE-small-zh-v1.5 ONNX](https://huggingface.co/Xenova/bge-small-zh-v1.5)、[CLIP ViT-B/32 ONNX](https://huggingface.co/Xenova/clip-vit-base-patch32)。第三方模型与运行时由脚本另行下载，各自遵循上游许可。

