# Working on the plugin

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt pyyaml
.venv/bin/python dev/build.py                       # writes manifest.yaml, provider/imagera.yaml and tools/*.yaml
.venv/bin/python -m unittest dev/test_plugin.py     # runs the whole plugin the way Dify does; spends nothing
dify plugin package .                               # makes the .difypkg (this folder is left out of it)
```

- `media/` is what the tools share: the model list, the inputs, the files and the steps of a run.
- `tools/` has one short class per tool. A module may hold one `Tool` class only, so a tool imports `media.tool`, never the class in it.
- `imagera/` is a copy of the [imagera](https://platform.imagera.ai) Python client, version 0.1.1, unchanged.
- Texts and parameters live in `dev/build.py`, once, in four languages.
