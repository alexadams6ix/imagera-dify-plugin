"""Writes manifest.yaml, provider/imagera.yaml and tools/*.yaml from the one description below.

    python dev/build.py

Change a text or a parameter here, never in the .yaml files.
"""

import pathlib
from typing import Any

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
VERSION = "0.1.1"
AUTHOR = NAME = "imagera"
KEYS_PAGE = "https://platform.imagera.ai/keys"
SOURCE = "https://github.com/alexadams6ix/imagera-dify-plugin"
TAGS = ["image", "videos", "design"]

Texts = dict[str, str]


def t(en: str, zh: str, ja: str, pt: str) -> Texts:
    return {"en_US": en, "zh_Hans": zh, "ja_JP": ja, "pt_BR": pt}


LABEL = t("Imagera", "Imagera", "Imagera", "Imagera")
DESCRIPTION = t(
    "Make pictures, videos, speech and music in Dify with one Imagera API key. Models, settings and prices are read live from "
    "the API. You can check the price before a run and set a limit for it. Needs an Imagera API account with a prepaid balance; "
    "a key of the type Test returns samples and charges nothing.",
    "用一个 Imagera API 密钥，在 Dify 中生成图片、视频、语音和音乐。模型、设置和价格均从 API 实时读取。运行前可以查询价格，并为每次运行设置上限。"
    "需要有预付余额的 Imagera API 账号；Test 类型的密钥只返回示例文件，不收费。",
    "Imagera の API キー 1 つで、Dify から画像、動画、音声、音楽を作成できます。モデル、設定、料金は API から最新の内容を読み込みます。"
    "実行前に料金を確認し、上限を設定できます。前払い残高のある Imagera API アカウントが必要です。Test タイプのキーはサンプルを返し、料金はかかりません。",
    "Crie imagens, vídeos, voz e música no Dify com uma única chave da API da Imagera. Modelos, opções e preços são lidos ao vivo "
    "da API. Você pode consultar o preço antes de rodar e definir um limite. Precisa de uma conta da API da Imagera com saldo "
    "pré-pago; uma chave do tipo Test devolve amostras e não cobra nada.",
)


def parameter(name: str, kind: str, form: str, label: Texts, human: Texts, llm: str = "", *, required: bool = False, **more: Any) -> dict[str, Any]:
    told = {"llm_description": llm} if form == "llm" else {}
    return {"name": name, "type": kind, "required": required, "label": label, "human_description": human, **told, "form": form, **more}


def prompt(human: Texts, llm: str, *, required: bool = True) -> dict[str, Any]:
    return parameter("prompt", "string", "llm", t("Prompt", "提示词", "プロンプト", "Prompt"), human, llm, required=required)


def files(human: Texts, llm: str, *, required: bool = False) -> dict[str, Any]:
    return parameter("files", "files", "llm", t("Files", "文件", "ファイル", "Arquivos"), human, llm, required=required)


ANY_FILES = files(
    t(
        "Pictures, videos or sounds the model should use.",
        "供模型使用的图片、视频或音频。",
        "モデルに使わせる画像、動画、音声。",
        "Imagens, vídeos ou sons que o modelo deve usar.",
    ),
    "Pictures, videos or sounds the model should use.",
)
MODEL_ID = parameter(
    "model",
    "string",
    "llm",
    t("Model ID", "模型 ID", "モデル ID", "ID do modelo"),
    t(
        'The id of a model. "Find models" lists them.',
        "模型的 ID，可用“查找模型”查询。",
        "モデルの ID。「モデルを探す」で確認できます。",
        'O id de um modelo. "Buscar modelos" mostra a lista.',
    ),
    "The id of a model, exactly as find_models returns it.",
    required=True,
)
SHAPE = parameter(
    "aspect_ratio",
    "string",
    "llm",
    t("Shape", "画面比例", "縦横比", "Formato"),
    t(
        "Like 16:9, 9:16 or 1:1. Left empty, the model's default is used.",
        "例如 16:9、9:16 或 1:1。留空则使用模型的默认值。",
        "16:9、9:16、1:1 など。空欄ならモデルの既定値になります。",
        "Como 16:9, 9:16 ou 1:1. Vazio: vale o padrão do modelo.",
    ),
    "The shape, like 16:9, 9:16 or 1:1. Leave out unless the user asked for one.",
)
MODEL = parameter(
    "model",
    "dynamic-select",
    "form",
    t("Model", "模型", "モデル", "Modelo"),
    t(
        "Left empty, the plugin takes the model with the lowest starting price that accepts your input.",
        "留空时，插件会使用能接受你的输入且起价最低的模型。",
        "空欄なら、入力を受け付けるモデルのうち開始価格が最も安いものを使います。",
        "Vazio: o plugin usa o modelo de menor preço inicial que aceita o que você enviou.",
    ),
)
SETTINGS = parameter(
    "settings",
    "string",
    "llm",
    t("More settings", "更多设置", "その他の設定", "Mais opções"),
    t(
        'Other settings of the model as JSON, like {"seed": 7}. "Find models" shows what a model takes.',
        '以 JSON 填写模型的其他设置，例如 {"seed": 7}。“查找模型”会显示模型支持的设置。',
        'モデルのその他の設定を JSON で入力します（例：{"seed": 7}）。使える設定は「モデルを探す」で確認できます。',
        'Outras opções do modelo em JSON, como {"seed": 7}. "Buscar modelos" mostra o que cada modelo aceita.',
    ),
    'Other settings of the model as one JSON object, like {"seed": 7}. Only settings that find_models lists for this model.',
)
LIMIT = parameter(
    "max_price_usd",
    "number",
    "form",
    t("Price limit (US$)", "价格上限（美元）", "料金の上限（米ドル）", "Limite de preço (US$)"),
    t(
        "A run that can cost more than this is not started.",
        "可能超过此金额的任务不会启动。",
        "この金額を超える可能性がある場合は実行しません。",
        "Uma execução que pode custar mais do que isso não começa.",
    ),
)
WAIT = parameter(
    "wait_seconds",
    "number",
    "form",
    t("Wait (seconds)", "等待时间（秒）", "待ち時間（秒）", "Espera (segundos)"),
    t(
        'How long to wait for the files, at most 540. After that you get a request id for "Get result".',
        "等待文件的最长时间，不超过 540 秒。超时后会返回请求 ID，可用“获取结果”领取。",
        "ファイルを待つ時間（最大 540 秒）。過ぎるとリクエスト ID が返るので、「結果を取得」で受け取れます。",
        'Quanto tempo esperar pelos arquivos, no máximo 540. Depois disso você recebe um id para "Buscar resultado".',
    ),
    default=300,
)
RUN = [SETTINGS, LIMIT, WAIT]

FILES_OF_A_RUN = {
    "request_id": {"type": "string", "description": "The id of the run."},
    "status": {"type": "string", "description": "COMPLETED, or IN_QUEUE or IN_PROGRESS when the wait was over first."},
    "price_usd": {"type": "number", "description": "What the run cost in US dollars."},
    "links": {"type": "array", "items": {"type": "string"}, "description": "The links to the files."},
}
COSTS = "This costs money on the user's Imagera balance: run it once for each thing the user asked for, never to try things out."

TOOLS: dict[str, dict[str, Any]] = {
    "generate_image": {
        "label": t("Generate image", "生成图片", "画像を生成", "Gerar imagem"),
        "human": t("Make a picture from text.", "根据文字生成图片。", "テキストから画像を作成します。", "Cria uma imagem a partir de texto."),
        "llm": f"Make a picture from a description. The picture comes back as a file. {COSTS}",
        "parameters": [
            prompt(
                t("What the picture should show.", "图片应呈现的内容。", "画像に描きたい内容。", "O que a imagem deve mostrar."),
                "What the picture should show, in one or a few sentences.",
            ),
            SHAPE,
            MODEL,
            *RUN,
        ],
        "output": FILES_OF_A_RUN,
    },
    "edit_image": {
        "label": t("Edit image", "编辑图片", "画像を編集", "Editar imagem"),
        "human": t(
            "Change a picture, or make a new one from several.",
            "修改图片，或用多张图片生成一张新图。",
            "画像を編集したり、複数の画像から新しい画像を作成します。",
            "Edita uma imagem ou cria uma nova a partir de várias.",
        ),
        "llm": f"Change a picture the user gave, or make a new one from several of them. The picture comes back as a file. {COSTS}",
        "parameters": [
            prompt(
                t("What should change, or what the new picture should show.", "要修改的内容，或新图片应呈现的内容。", "変更したい点、または新しい画像の内容。", "O que mudar, ou o que a nova imagem deve mostrar."),
                "What should change, or what the new picture should show.",
            ),
            files(
                t("The pictures to work with.", "要使用的图片。", "使用する画像。", "As imagens de partida."),
                "The pictures to work with.",
                required=True,
            ),
            SHAPE,
            MODEL,
            *RUN,
        ],
        "output": FILES_OF_A_RUN,
    },
    "generate_video": {
        "label": t("Generate video", "生成视频", "動画を生成", "Gerar vídeo"),
        "human": t(
            "Make a video from text, or bring a picture to life.",
            "根据文字生成视频，或让图片动起来。",
            "テキストから動画を作成したり、画像を動かしたりします。",
            "Cria um vídeo a partir de texto ou dá movimento a uma imagem.",
        ),
        "llm": f"Make a video from a description, or from a picture the user gave. It can take several minutes. {COSTS}",
        "parameters": [
            prompt(
                t("What happens in the video.", "视频中发生的内容。", "動画で起こること。", "O que acontece no vídeo."),
                "What happens in the video: who or what is seen, what moves, how the camera moves.",
            ),
            ANY_FILES,
            parameter(
                "duration",
                "number",
                "llm",
                t("Length (seconds)", "时长（秒）", "長さ（秒）", "Duração (segundos)"),
                t("Longer costs more.", "越长费用越高。", "長いほど料金が上がります。", "Quanto mais longo, mais caro."),
                "Length in seconds. Leave out unless the user asked for one; longer costs more.",
            ),
            parameter(
                "resolution",
                "string",
                "llm",
                t("Resolution", "分辨率", "解像度", "Resolução"),
                t(
                    "Like 480p, 720p or 1080p. Higher costs more.",
                    "例如 480p、720p 或 1080p。越高费用越高。",
                    "480p、720p、1080p など。高いほど料金が上がります。",
                    "Como 480p, 720p ou 1080p. Quanto maior, mais caro.",
                ),
                "Like 480p, 720p or 1080p. Leave out unless the user asked for one; higher costs more.",
            ),
            SHAPE,
            MODEL,
            *RUN,
        ],
        "output": FILES_OF_A_RUN,
    },
    "generate_speech": {
        "label": t("Generate speech", "生成语音", "音声を生成", "Gerar voz"),
        "human": t("Turn text into speech.", "将文字转换为语音。", "テキストを音声にします。", "Transforma texto em voz."),
        "llm": f"Speak a text aloud. The sound comes back as a file. {COSTS}",
        "parameters": [
            parameter(
                "text",
                "string",
                "llm",
                t("Text", "文本", "テキスト", "Texto"),
                t("The words to speak.", "要朗读的文字。", "読み上げる文章。", "As palavras a falar."),
                "The words to speak, exactly as they should be said.",
                required=True,
            ),
            parameter(
                "voice",
                "string",
                "llm",
                t("Voice", "声音", "声", "Voz"),
                t(
                    "The name of a voice the model has. Left empty, its default voice speaks.",
                    "模型支持的声音名称。留空则使用默认声音。",
                    "モデルにある声の名前。空欄なら既定の声になります。",
                    "O nome de uma voz do modelo. Vazio: fala a voz padrão.",
                ),
                "The name of a voice the model has. Leave out unless the user asked for one.",
            ),
            MODEL,
            *RUN,
        ],
        "output": FILES_OF_A_RUN,
    },
    "generate_music": {
        "label": t("Generate music", "生成音乐", "音楽を生成", "Gerar música"),
        "human": t(
            "Make a song or background music from a description.",
            "根据描述生成歌曲或背景音乐。",
            "説明文から曲や BGM を作成します。",
            "Cria uma música ou trilha de fundo a partir de uma descrição.",
        ),
        "llm": f"Make a song or background music from a description. The sound comes back as a file. {COSTS}",
        "parameters": [
            prompt(
                t("The style, mood and instruments.", "风格、情绪和乐器。", "スタイル、雰囲気、楽器。", "O estilo, o clima e os instrumentos."),
                "The style, mood, tempo and instruments of the music.",
            ),
            MODEL,
            *RUN,
        ],
        "output": FILES_OF_A_RUN,
    },
    "run_model": {
        "label": t("Run any model", "运行任意模型", "任意のモデルを実行", "Rodar qualquer modelo"),
        "human": t(
            "Run any model by its id: upscalers, lip sync, sound effects, 3D and more.",
            "按 ID 运行任意模型：放大、对口型、音效、3D 等。",
            "ID を指定して任意のモデルを実行します。高解像度化、リップシンク、効果音、3D など。",
            "Roda qualquer modelo pelo id: ampliação, sincronia labial, efeitos sonoros, 3D e mais.",
        ),
        "llm": f"Run any model by its id, for what the other tools do not cover. Call find_models first to see what the model needs. {COSTS}",
        "parameters": [
            MODEL_ID,
            prompt(
                t("For models that take text.", "适用于接受文字的模型。", "テキストを受け付けるモデル用。", "Para modelos que recebem texto."),
                "The text for the model, when it takes one.",
                required=False,
            ),
            ANY_FILES,
            *RUN,
        ],
        "output": FILES_OF_A_RUN,
    },
    "estimate_price": {
        "label": t("Check price", "查询价格", "料金を確認", "Consultar preço"),
        "human": t(
            "See what a run costs without running it.",
            "只查询费用，不实际运行。",
            "実行せずに料金を確認します。",
            "Mostra quanto custa uma execução sem rodar nada.",
        ),
        "llm": "See what a run of a model would cost in US dollars, with the same input as run_model. Nothing is run or charged.",
        "parameters": [
            MODEL_ID,
            prompt(
                t("For models that take text.", "适用于接受文字的模型。", "テキストを受け付けるモデル用。", "Para modelos que recebem texto."),
                "The text for the model, when it takes one.",
                required=False,
            ),
            ANY_FILES,
            SETTINGS,
        ],
        "output": {
            "model": {"type": "string", "description": "The id of the model."},
            "price_usd": {"type": "number", "description": "What the run would cost in US dollars."},
            "most_usd": {"type": "number", "description": "The most it can cost, when a backup server has to finish it."},
        },
    },
    "get_result": {
        "label": t("Get result", "获取结果", "結果を取得", "Buscar resultado"),
        "human": t(
            "Collect the files of a run that was still going.",
            "领取尚未完成的任务的文件。",
            "実行中だったリクエストのファイルを受け取ります。",
            "Busca os arquivos de uma execução que ainda estava em andamento.",
        ),
        "llm": "Collect the files of a run whose request id another tool returned with the words Still running. Costs nothing.",
        "parameters": [
            parameter(
                "request_id",
                "string",
                "llm",
                t("Request ID", "请求 ID", "リクエスト ID", "ID do pedido"),
                t(
                    "The id another tool gave you.",
                    "其他工具返回的 ID。",
                    "ほかのツールから返された ID。",
                    "O id que outra ferramenta devolveu.",
                ),
                "The request_id another tool returned.",
                required=True,
            ),
            WAIT,
        ],
        "output": FILES_OF_A_RUN,
    },
    "find_models": {
        "label": t("Find models", "查找模型", "モデルを探す", "Buscar modelos"),
        "human": t(
            "Search the live model list, or read the settings of one model.",
            "搜索实时模型列表，或查看某个模型的设置。",
            "最新のモデル一覧を検索したり、モデルの設定を確認します。",
            "Procura na lista atual de modelos ou mostra as opções de um modelo.",
        ),
        "llm": "Search the models by words, or pass one model id to read every setting it takes. Costs nothing.",
        "parameters": [
            parameter(
                "query",
                "string",
                "llm",
                t("Search", "搜索", "検索", "Busca"),
                t(
                    "Words like upscale or lip sync, or a model id.",
                    "英文关键词，例如 upscale 或 lip sync，也可以是模型 ID。",
                    "upscale や lip sync などの英単語、またはモデル ID。",
                    "Palavras em inglês, como upscale ou lip sync, ou o id de um modelo.",
                ),
                "English words like upscale, lip sync or dubbing, or one model id. Leave out to list the lowest-priced models.",
            ),
            parameter(
                "kind",
                "select",
                "llm",
                t("Makes", "生成内容", "作成するもの", "Cria"),
                t("What the model makes.", "模型生成的内容类型。", "モデルが作成するもの。", "O que o modelo cria."),
                "What the model makes.",
                options=[
                    {"value": "image", "label": t("Pictures", "图片", "画像", "Imagens")},
                    {"value": "video", "label": t("Videos", "视频", "動画", "Vídeos")},
                    {"value": "audio", "label": t("Sound", "音频", "音声", "Áudio")},
                    {"value": "model3d", "label": t("3D models", "3D 模型", "3D モデル", "Modelos 3D")},
                ],
            ),
        ],
        "output": {"models": {"type": "array", "items": {"type": "object"}, "description": "The models that fit, lowest starting price first."}},
    },
}


def write(path: str, content: dict[str, Any]) -> None:
    head = "" if path == "manifest.yaml" else "# Written by dev/build.py. Change the texts there.\n"
    text = yaml.dump(content, Dumper=Plain, allow_unicode=True, sort_keys=False, width=10_000)
    (ROOT / path).write_text(head + text, encoding="utf-8")


class Plain(yaml.SafeDumper):
    """Writes a repeated text out in full instead of pointing at the first one."""

    def ignore_aliases(self, data: Any) -> bool:
        return True


def main() -> None:
    write(
        "manifest.yaml",
        {
            "version": VERSION,
            "type": "plugin",
            "author": AUTHOR,
            "name": NAME,
            "repo": SOURCE,
            "contact": "support@imagera.ai",
            "label": LABEL,
            "description": DESCRIPTION,
            "icon": "icon.png",
            "tags": TAGS,
            "resource": {"memory": 268_435_456, "permission": {}},
            "plugins": {"tools": [f"provider/{NAME}.yaml"]},
            "meta": {
                "version": "0.0.1",
                "arch": ["amd64", "arm64"],
                "runner": {"language": "python", "version": "3.12", "entrypoint": "main"},
                "minimum_dify_version": "1.9.0",
            },
            "created_at": "2026-12-25T00:00:00Z",
            "privacy": "PRIVACY.md",
            "verified": False,
            "network": {"domains": ["api.imagera.ai", "cdn.imagera.ai", "media.imagera.ai"]},
        },
    )
    write(
        f"provider/{NAME}.yaml",
        {
            "identity": {"author": AUTHOR, "name": NAME, "label": LABEL, "description": DESCRIPTION, "icon": "icon.png", "tags": TAGS},
            "credentials_for_provider": {
                "api_key": {
                    "type": "secret-input",
                    "required": True,
                    "label": t("Imagera API key", "Imagera API 密钥", "Imagera API キー", "Chave da API da Imagera"),
                    "placeholder": t("Paste your key", "粘贴你的密钥", "キーを貼り付け", "Cole sua chave"),
                    "help": t(
                        "Make a key at platform.imagera.ai. Pick the type Test to try the plugin without paying.",
                        "在 platform.imagera.ai 创建密钥。选择 Test 类型可免费试用插件。",
                        "platform.imagera.ai でキーを作成してください。Test タイプを選ぶと、料金なしでプラグインを試せます。",
                        "Crie uma chave em platform.imagera.ai. Escolha o tipo Test para experimentar o plugin sem pagar.",
                    ),
                    "url": KEYS_PAGE,
                }
            },
            "tools": [f"tools/{name}.yaml" for name in TOOLS],
            "extra": {"python": {"source": f"provider/{NAME}.py"}},
        },
    )
    for name, tool in TOOLS.items():
        write(
            f"tools/{name}.yaml",
            {
                "identity": {"name": name, "author": AUTHOR, "label": tool["label"]},
                "description": {"human": tool["human"], "llm": tool["llm"]},
                "parameters": tool["parameters"],
                "output_schema": {"type": "object", "properties": tool["output"]},
                "extra": {"python": {"source": f"tools/{name}.py"}},
            },
        )


if __name__ == "__main__":
    main()
