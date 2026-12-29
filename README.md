# Imagera for Dify

**Author:** [imagera](https://imagera.ai) · **Version:** 0.1.2 · **Type:** tool · **Source:** https://github.com/alexadams6ix/imagera-dify-plugin · **Contact:** support@imagera.ai

Make pictures, videos, speech and music inside Dify workflows, chatflows and agents, with one API key from [Imagera](https://imagera.ai). We make Imagera and this plugin.

The plugin holds no list of models. It reads the models, their settings and their prices from the [Imagera API](https://platform.imagera.ai) each time, so a new model shows up in your menu without a plugin update.

## Tools

| Tool | What it does | Costs money |
|---|---|---|
| Generate image | Makes a picture from text | yes |
| Edit image | Changes a picture, or makes a new one from several | yes |
| Generate video | Makes a video from text, or from a picture | yes |
| Generate speech | Speaks a text | yes |
| Generate music | Makes a song or background music from a description | yes |
| Run any model | Runs any model by its id: upscalers, lip sync, sound effects, 3D and more | yes |
| Check price | Tells what a run costs, and the most it can cost, without running it | no |
| Get result | Collects the files of a run that was still going | no |
| Find models | Searches the model list, or shows every setting of one model | no |

## Set up

1. Make an account at [platform.imagera.ai](https://platform.imagera.ai) and open [API keys](https://platform.imagera.ai/keys).
2. Make a key. A key of the type **Test** answers with sample files and charges nothing, which is enough to build and check a workflow. A live key needs a prepaid balance.
3. In Dify, open the plugin, choose **Authorize** and paste the key. Dify checks it with a request that costs nothing.

The same steps are in our [Dify guide](https://platform.imagera.ai/docs/integrations#dify).

## Use it in a workflow

Add **Generate image** to a workflow, connect the prompt and run it. The picture arrives in the node's `files`, like any other file in Dify. These variables come with it:

| Variable | Type | Meaning |
|---|---|---|
| `request_id` | string | The id of the run |
| `status` | string | `COMPLETED`, or `IN_QUEUE` or `IN_PROGRESS` when the wait was over first |
| `price_usd` | number | What the run cost in US dollars |
| `links` | array[string] | The links to the files |

**Model.** The menu shows every model that can do the job and its starting price. Leave it empty and the plugin takes the model with the lowest starting price that accepts your input.

**Price limit.** Set one and the plugin asks for the price first. A run that can cost more is not started.

**Wait.** Videos can take several minutes. When the wait is over first, you get the `request_id`. The run goes on, is charged once, and **Get result** collects its files later.

**More settings.** Every model has settings of its own, such as a seed or a style. **Find models** with the id of a model shows them all; pass them as JSON, for example `{"seed": 7}`.

## Use it with an agent

Give the agent **Find models** and **Check price** next to the tools that make things. The model menu, the price limit and the wait are set by you, not by the agent.

## Limits

- Files you attach may have up to 50 MB (videos 100 MB). A key of the type Test cannot upload files, so try Edit image with a live key.
- A result of more than 30 MB comes back as a link, because Dify agents take no larger files from a plugin.
- The links work while the file is in your Imagera library. Videos are deleted there after 7 to 90 days, depending on your plan. Dify keeps its own copy of every file it was handed.
- Runs carry the tag `dify`. `GET /v1/usage?group_by=tag` in the [Imagera API](https://platform.imagera.ai/docs) tells you what this plugin spent.
- The content filter of a model cannot be switched off from this plugin.

## When something goes wrong

| Message | What to do |
|---|---|
| Your key is refused | Make a new one at [platform.imagera.ai/keys](https://platform.imagera.ai/keys) and authorize again |
| Not enough balance | Add funds in the console, or try with a key of the type Test |
| The run may have started | The line dropped before the answer came. Look at [your runs](https://platform.imagera.ai/requests) before you run it again |
| The model has no such setting | The message lists what the model takes; pick from that list or another model |

Questions and mistakes: [open an issue](https://github.com/alexadams6ix/imagera-dify-plugin/issues) or write to support@imagera.ai. What the plugin sends and where: [PRIVACY.md](PRIVACY.md).
